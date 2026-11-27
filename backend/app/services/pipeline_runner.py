"""Pipeline runner orchestrator - orchestrates the end-to-end video creation and publishing pipeline."""
import asyncio
from datetime import datetime, time
from typing import Optional
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession
from app.core.database import AsyncSessionLocal
from app.models import Topic, VideoMetadata, PipelineRun, ScheduleConfig
from app.services.topic_ideation import topic_ideation_service
from app.services.script_writer import script_writer_service
from app.services.tts_service import tts_service
from app.services.visual_generator import visual_generator_service
from app.services.video_assembler import video_assembler_service
from app.services.youtube_uploader import youtube_uploader_service
from app.services.instagram_uploader import instagram_uploader_service
from app.core.config import get_settings

settings = get_settings()


class PipelineRunnerService:
    """Orchestrator for the end-to-end video automation pipeline."""

    def __init__(self):
        self.settings = settings

    async def run_daily_pipeline(self, slot_name: str = "morning") -> dict:
        """
        Run the complete pipeline for a scheduled slot:
        1. Select diverse topic
        2. Generate script (LLM)
        3. Generate voiceover (ElevenLabs/OpenAI) + music ducking
        4. Generate visuals per scene (Replicate/Flux)
        5. Assemble video (FFmpeg Ken Burns + Captions + Branding)
        6. Upload to YouTube Shorts & Instagram Reels
        7. Record metadata and pipeline run stats
        """
        run_start = datetime.utcnow()
        run_id = f"run_{run_start.strftime('%Y%m%d_%H%M%S')}_{slot_name}"

        async with AsyncSessionLocal() as session:
            # Create pipeline run log
            pipeline_run = PipelineRun(
                run_id=run_id,
                job_name=f"daily_video_{slot_name}",
                status="running",
                started_at=run_start,
            )
            session.add(pipeline_run)
            await session.commit()

            try:
                # Step 1: Select topic
                print(f"[{run_id}] Step 1: Selecting topic...")
                topic = await topic_ideation_service.select_diverse_topic(session)
                if not topic:
                    raise ValueError("No available topics found in database")

                topic.status = "generating"
                await session.commit()
                print(f"[{run_id}] Selected topic: {topic.title} ({topic.category})")

                # Step 2: Generate script
                print(f"[{run_id}] Step 2: Generating script...")
                script = await script_writer_service.generate_script(
                    title=topic.title,
                    category=topic.category,
                    keywords=topic.keywords.split(",") if topic.keywords else [],
                )

                topic.script_json = script_writer_service.script_to_dict(script)
                await session.commit()
                print(f"[{run_id}] Script generated with {len(script.scenes)} scenes")

                # Step 3: Generate TTS audio per scene and combine
                print(f"[{run_id}] Step 3: Generating voiceover audio...")
                audio_paths = []
                for scene in script.scenes:
                    audio_path = await tts_service.generate_scene_audio(
                        text=scene.voiceover,
                        scene_number=scene.scene_number,
                        topic_id=topic.id,
                    )
                    audio_paths.append(audio_path)

                combined_audio = await tts_service.combine_scene_audio(
                    topic_id=topic.id,
                    scene_count=len(script.scenes),
                )
                final_audio = await tts_service.add_background_music(
                    voiceover_path=combined_audio,
                    topic_id=topic.id,
                )
                print(f"[{run_id}] Voiceover and music mixed successfully")

                # Step 4: Generate visuals per scene
                print(f"[{run_id}] Step 4: Generating scene visuals...")
                scenes_dict = [
                    {
                        "scene_number": s.scene_number,
                        "visual_prompt": s.visual_prompt,
                        "character_action": s.character_action,
                    }
                    for s in script.scenes
                ]
                visual_results = await visual_generator_service.generate_all_scene_visuals(
                    topic_id=topic.id,
                    scenes=scenes_dict,
                    category=topic.category,
                )
                print(f"[{run_id}] Generated {len(visual_results)} scene visuals")

                # Step 5: Assemble final video
                print(f"[{run_id}] Step 5: Assembling video...")
                assembly_result = await video_assembler_service.assemble_video(
                    topic_id=topic.id,
                    scenes=[
                        {
                            "scene_number": s.scene_number,
                            "duration_seconds": s.duration_seconds,
                            "on_screen_text": s.on_screen_text,
                        }
                        for s in script.scenes
                    ],
                    voiceover_path=final_audio,
                    output_filename="final_short.mp4",
                )
                topic.video_path = str(assembly_result.output_path)
                topic.status = "ready"
                await session.commit()
                print(f"[{run_id}] Video assembled: {assembly_result.output_path} ({assembly_result.duration_seconds:.1f}s)")

                # Step 6: Upload to platforms
                print(f"[{run_id}] Step 6: Uploading to YouTube and Instagram...")
                thumbnail_path = self.settings.VISUAL_OUTPUT_DIR / topic.id / "scene_01.png"

                # Upload to YouTube Shorts
                yt_result = None
                try:
                    yt_result = await youtube_uploader_service.upload_video(
                        video_path=assembly_result.output_path,
                        title=script.seo_title,
                        description=script.seo_description,
                        tags=script.seo_tags,
                        privacy_status="public",
                        is_short=True,
                        thumbnail_path=thumbnail_path if thumbnail_path.exists() else None,
                    )
                    print(f"[{run_id}] Uploaded to YouTube Shorts: {yt_result.video_url}")
                except Exception as e:
                    print(f"[{run_id}] YouTube upload failed: {e}")

                # Upload to Instagram Reels
                ig_result = None
                try:
                    ig_result = await instagram_uploader_service.upload_reel(
                        video_path=assembly_result.output_path,
                        caption=script.instagram_caption,
                    )
                    print(f"[{run_id}] Uploaded to Instagram Reels: {ig_result.permalink}")
                except Exception as e:
                    print(f"[{run_id}] Instagram upload failed: {e}")

                # Save metadata
                metadata = VideoMetadata(
                    topic_id=topic.id,
                    youtube_video_id=yt_result.video_id if yt_result else None,
                    youtube_url=yt_result.video_url if yt_result else None,
                    instagram_media_id=ig_result.media_id if ig_result else None,
                    instagram_url=ig_result.permalink if ig_result else None,
                    seo_title=script.seo_title,
                    seo_description=script.seo_description,
                    seo_tags=",".join(script.seo_tags),
                    instagram_caption=script.instagram_caption,
                )
                session.add(metadata)

                topic.status = "uploaded"
                topic.scheduled_time = datetime.utcnow()
                await session.commit()

                # Update pipeline run success
                pipeline_run.status = "success"
                pipeline_run.completed_at = datetime.utcnow()
                pipeline_run.details = f"Successfully generated and uploaded topic: {topic.title}"
                await session.commit()

                return {
                    "status": "success",
                    "run_id": run_id,
                    "topic_id": topic.id,
                    "title": topic.title,
                    "youtube_url": yt_result.video_url if yt_result else None,
                    "instagram_url": ig_result.permalink if ig_result else None,
                }

            except Exception as e:
                import traceback
                traceback.print_exc()
                pipeline_run.status = "failed"
                pipeline_run.completed_at = datetime.utcnow()
                pipeline_run.error_message = str(e)
                await session.commit()

                return {
                    "status": "failed",
                    "run_id": run_id,
                    "error": str(e),
                }


# Singleton instance
pipeline_runner_service = PipelineRunnerService()