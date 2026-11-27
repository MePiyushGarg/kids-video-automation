"""Video assembly service - combines visuals, audio, captions, and effects into final Shorts/Reels."""
import asyncio
import os
from pathlib import Path
from typing import Optional
from dataclasses import dataclass
import ffmpeg
from app.core.config import get_settings

settings = get_settings()

@dataclass
class VideoAssemblyResult:
    """Result of video assembly."""
    output_path: Path
    duration_seconds: float
    resolution: tuple[int, int]
    file_size_bytes: int


class VideoAssemblerService:
    """Service for assembling final video from scenes, audio, and effects."""

    def __init__(self):
        self.settings = settings

    async def assemble_video(
        self,
        topic_id: str,
        scenes: list[dict],
        voiceover_path: Path,
        background_music_path: Optional[Path] = None,
        output_filename: str = "final_video.mp4",
    ) -> VideoAssemblyResult:
        """
        Assemble final 9:16 video from scene images, voiceover, and music.

        Pipeline:
        1. Apply Ken Burns effect to each scene image
        2. Sync each scene video segment to voiceover timing
        3. Concatenate all scene segments
        4. Add animated captions synced to audio
        5. Add intro/outro branding
        6. Mix background music with ducking
        7. Output 1080x1920 MP4 (H.264, 30fps)
        """
        output_dir = self.settings.VIDEO_OUTPUT_DIR / topic_id
        output_dir.mkdir(parents=True, exist_ok=True)

        # Step 1: Create video segments from scene images with Ken Burns
        scene_videos = await self._create_scene_videos(topic_id, scenes)

        # Step 2: Get audio durations for sync
        voiceover_duration = await self._get_audio_duration(voiceover_path)

        # Step 3: Calculate scene timings based on script durations
        scene_timings = self._calculate_scene_timings(scenes, voiceover_duration)

        # Step 4: Trim/extend each scene video to match voiceover timing
        timed_scenes = await self._time_scene_videos(scene_videos, scene_timings)

        # Step 5: Concatenate all scene videos
        concatenated_path = await self._concatenate_scenes(timed_scenes, topic_id)

        # Step 6: Add animated captions
        captioned_path = await self._add_captions(concatenated_path, scenes, scene_timings, topic_id)

        # Step 7: Add intro/outro branding
        branded_path = await self._add_branding(captioned_path, topic_id)

        # Step 8: Mix with background music
        final_path = await self._mix_audio(branded_path, voiceover_path, background_music_path, topic_id)

        # Step 9: Final encoding for platform
        platform_path = await self._encode_for_platform(final_path, output_dir / output_filename)

        # Get final metadata
        probe = ffmpeg.probe(str(platform_path))
        duration = float(probe['format']['duration'])
        width = int(probe['streams'][0]['width'])
        height = int(probe['streams'][0]['height'])
        file_size = int(probe['format']['size'])

        return VideoAssemblyResult(
            output_path=platform_path,
            duration_seconds=duration,
            resolution=(width, height),
            file_size_bytes=file_size,
        )

    async def _create_scene_videos(self, topic_id: str, scenes: list[dict]) -> list[Path]:
        """Create video segment for each scene image with Ken Burns effect."""
        visual_dir = self.settings.VISUAL_OUTPUT_DIR / topic_id
        scene_videos = []

        for scene in scenes:
            scene_num = scene["scene_number"]
            image_path = visual_dir / f"scene_{scene_num:02d}.png"
            output_path = visual_dir / f"scene_{scene_num:02d}_kb.mp4"

            if not image_path.exists():
                print(f"Warning: Scene image not found: {image_path}")
                continue

            # Apply Ken Burns effect
            await self._apply_ken_burns(image_path, output_path, scene.get("duration_seconds", 5))
            scene_videos.append(output_path)

        return scene_videos

    async def _apply_ken_burns(self, image_path: Path, output_path: Path, duration: float) -> Path:
        """Apply slow zoom/pan (Ken Burns) effect to static image."""
        # Ken Burns parameters
        zoom_factor = self.settings.KEN_BURNS_ZOOM_FACTOR
        fps = self.settings.VIDEO_FPS

        # Calculate zoompan filter parameters
        # Slow zoom from 1.0 to zoom_factor over duration
        zoom_expr = f'min(zoom+{(zoom_factor - 1.0) / (duration * fps):.6f},{zoom_factor})'

        (
            ffmpeg
            .input(str(image_path), loop=1, t=duration, framerate=fps)
            .filter(
                'zoompan',
                z=zoom_expr,
                x='iw/2-(iw/zoom/2)',
                y='ih/2-(ih/zoom/2)',
                d=int(duration * fps),
                s=f'{self.settings.VIDEO_WIDTH}x{self.settings.VIDEO_HEIGHT}',
            )
            .filter('setsar', '1/1')
            .output(
                str(output_path),
                vcodec='libx264',
                pix_fmt='yuv420p',
                r=fps,
                preset='medium',
                crf=20,
            )
            .overwrite_output()
            .run(quiet=True)
        )

        return output_path

    async def _get_audio_duration(self, audio_path: Path) -> float:
        """Get audio duration in seconds."""
        probe = ffmpeg.probe(str(audio_path))
        return float(probe['format']['duration'])

    def _calculate_scene_timings(self, scenes: list[dict], total_audio_duration: float) -> list[dict]:
        """Calculate start/end times for each scene based on script durations."""
        script_total = sum(s.get("duration_seconds", 5) for s in scenes)

        # If script total doesn't match audio, scale proportionally
        scale_factor = total_audio_duration / script_total if script_total > 0 else 1.0

        timings = []
        current_time = 0.0

        for scene in scenes:
            script_duration = scene.get("duration_seconds", 5)
            actual_duration = script_duration * scale_factor

            timings.append({
                "scene_number": scene["scene_number"],
                "start_time": current_time,
                "end_time": current_time + actual_duration,
                "duration": actual_duration,
            })
            current_time += actual_duration

        return timings

    async def _time_scene_videos(self, scene_videos: list[Path], scene_timings: list[dict]) -> list[Path]:
        """Trim or extend each scene video to match calculated timings."""
        timed_paths = []

        for i, (video_path, timing) in enumerate(zip(scene_videos, scene_timings)):
            if not video_path.exists():
                continue

            output_path = video_path.parent / f"{video_path.stem}_timed.mp4"
            target_duration = timing["duration"]

            # Get current video duration
            probe = ffmpeg.probe(str(video_path))
            current_duration = float(probe['format']['duration'])

            if abs(current_duration - target_duration) < 0.1:
                # Already close enough
                timed_paths.append(video_path)
            elif current_duration > target_duration:
                # Trim
                (
                    ffmpeg
                    .input(str(video_path), t=target_duration)
                    .output(str(output_path), vcodec='copy')
                    .overwrite_output()
                    .run(quiet=True)
                )
                timed_paths.append(output_path)
            else:
                # Extend by looping last frame
                (
                    ffmpeg
                    .input(str(video_path), stream_loop=-1, t=target_duration)
                    .output(str(output_path), vcodec='libx264', pix_fmt='yuv420p', r=self.settings.VIDEO_FPS)
                    .overwrite_output()
                    .run(quiet=True)
                )
                timed_paths.append(output_path)

        return timed_paths

    async def _concatenate_scenes(self, scene_videos: list[Path], topic_id: str) -> Path:
        """Concatenate all timed scene videos."""
        output_dir = self.settings.VIDEO_OUTPUT_DIR / topic_id
        concat_file = output_dir / "concat_scenes.txt"
        output_path = output_dir / "concatenated.mp4"

        # Write concat list
        with open(concat_file, "w") as f:
            for video_path in scene_videos:
                if video_path.exists():
                    f.write(f"file '{video_path.absolute()}'\n")

        # Concatenate
        (
            ffmpeg
            .input(str(concat_file), f='concat', safe=0)
            .output(str(output_path), vcodec='copy')
            .overwrite_output()
            .run(quiet=True)
        )

        return output_path

    async def _add_captions(
        self,
        video_path: Path,
        scenes: list[dict],
        scene_timings: list[dict],
        topic_id: str,
    ) -> Path:
        """Add animated captions synced to voiceover."""
        output_dir = self.settings.VIDEO_OUTPUT_DIR / topic_id
        output_path = output_dir / "captioned.mp4"

        # Build drawtext filter chain for each scene's on_screen_text
        filter_parts = []

        for scene, timing in zip(scenes, scene_timings):
            text = scene.get("on_screen_text", "").replace("'", "\\'").replace(":", "\\:")
            if not text:
                continue

            start = timing["start_time"]
            end = timing["end_time"]

            # Animated caption: fade in, stay, fade out
            # Using drawtext with enable timeline
            filter_parts.append(
                f"drawtext="
                f"text='{text}':"
                f"fontfile={self._get_font_path()}:"
                f"fontsize=60:"
                f"fontcolor=white:"
                f"borderw=3:"
                f"bordercolor=black:"
                f"x=(w-text_w)/2:"
                f"y=h*0.85:"
                f"enable='between(t,{start:.2f},{end:.2f})':"
                f"alpha='if(lt(t,{start+0.5:.2f}),(t-{start})/0.5,if(gt(t,{end-0.5:.2f}),({end}-t)/0.5,1))'"
            )

        if not filter_parts:
            # No captions, just copy
            import shutil
            shutil.copy2(video_path, output_path)
            return output_path

        filter_complex = ",".join(filter_parts)

        (
            ffmpeg
            .input(str(video_path))
            .filter_complex(filter_complex)
            .output(str(output_path), vcodec='libx264', pix_fmt='yuv420p', crf=20, preset='medium')
            .overwrite_output()
            .run(quiet=True)
        )

        return output_path

    def _get_font_path(self) -> str:
        """Get path to a suitable font for captions."""
        # Try common font locations
        font_paths = [
            "/System/Library/Fonts/Helvetica.ttc",
            "/System/Library/Fonts/Arial.ttf",
            "/Library/Fonts/Arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        ]

        for path in font_paths:
            if Path(path).exists():
                return path

        # Fallback to default
        return "sans"

    async def _add_branding(self, video_path: Path, topic_id: str) -> Path:
        """Add intro logo animation and outro subscribe screen."""
        output_dir = self.settings.VIDEO_OUTPUT_DIR / topic_id
        output_path = output_dir / "branded.mp4"

        # Create intro (1 second logo animation)
        intro_path = await self._create_intro(output_dir)

        # Create outro (2 seconds with subscribe CTA)
        outro_path = await self._create_outro(output_dir)

        # Concatenate intro + main + outro
        concat_file = output_dir / "concat_branded.txt"
        with open(concat_file, "w") as f:
            f.write(f"file '{intro_path.absolute()}'\n")
            f.write(f"file '{video_path.absolute()}'\n")
            f.write(f"file '{outro_path.absolute()}'\n")

        (
            ffmpeg
            .input(str(concat_file), f='concat', safe=0)
            .output(str(output_path), vcodec='libx264', pix_fmt='yuv420p', crf=20, preset='medium')
            .overwrite_output()
            .run(quiet=True)
        )

        return output_path

    async def _create_intro(self, output_dir: Path) -> Path:
        """Create 1-second intro animation with Pip logo."""
        intro_path = output_dir / "intro.mp4"

        # Create animated logo reveal
        # Using a simple color background with animated text for now
        (
            ffmpeg
            .input('color=c=#FFD93D:size=1080x1920:rate=30', f='lavfi', t=1)
            .filter_complex(
                "drawtext="
                "text='Pip\\'s Learning Adventures':"
                "fontfile=/System/Library/Fonts/Helvetica.ttc:"
                "fontsize=80:"
                "fontcolor=#2D2D2D:"
                "x=(w-text_w)/2:"
                "y=(h-text_h)/2:"
                "alpha='if(lt(t,0.3),t/0.3,if(gt(t,0.7),(1-t)/0.3,1))'"
            )
            .output(str(intro_path), vcodec='libx264', pix_fmt='yuv420p', r=30, crf=20)
            .overwrite_output()
            .run(quiet=True)
        )

        return intro_path

    async def _create_outro(self, output_dir: Path) -> Path:
        """Create 2-second outro with subscribe CTA."""
        outro_path = output_dir / "outro.mp4"

        (
            ffmpeg
            .input('color=c=#00B4D8:size=1080x1920:rate=30', f='lavfi', t=2)
            .filter_complex(
                "drawtext="
                "text='Subscribe for more!':"
                "fontfile=/System/Library/Fonts/Helvetica.ttc:"
                "fontsize=70:"
                "fontcolor=white:"
                "x=(w-text_w)/2:"
                "y=(h-text_h)/2-50:"
                "alpha='if(lt(t,0.5),t/0.5,1)';"
                "drawtext="
                "text='🐧 @PipThePenguin':"
                "fontfile=/System/Library/Fonts/Helvetica.ttc:"
                "fontsize=50:"
                "fontcolor=#FFD93D:"
                "x=(w-text_w)/2:"
                "y=(h-text_h)/2+50:"
                "alpha='if(lt(t,0.5),t/0.5,1)'"
            )
            .output(str(outro_path), vcodec='libx264', pix_fmt='yuv420p', r=30, crf=20)
            .overwrite_output()
            .run(quiet=True)
        )

        return outro_path

    async def _mix_audio(
        self,
        video_path: Path,
        voiceover_path: Path,
        background_music_path: Optional[Path],
        topic_id: str,
    ) -> Path:
        """Mix voiceover with background music (ducked) into video."""
        output_dir = self.settings.VIDEO_OUTPUT_DIR / topic_id
        output_path = output_dir / "mixed_audio.mp4"

        if background_music_path and background_music_path.exists():
            # Mix with background music ducking
            (
                ffmpeg
                .input(str(video_path))
                .input(str(voiceover_path))
                .input(str(background_music_path), stream_loop=-1)
                .filter_complex(
                    f"[1:a]volume=1.0[vo];"
                    f"[2:a]volume={self.settings.BACKGROUND_MUSIC_VOLUME_DB}dB,aloop=loop=-1:size=44100*3600[bg];"
                    f"[vo][bg]amix=inputs=2:duration=first:dropout_transition=2[aout]"
                )
                .output(str(output_path), map='0:v', map='[aout]', vcodec='copy', acodec='aac', audio_bitrate='128k')
                .overwrite_output()
                .run(quiet=True)
            )
        else:
            # Just add voiceover
            (
                ffmpeg
                .input(str(video_path))
                .input(str(voiceover_path))
                .output(str(output_path), map='0:v', map='1:a', vcodec='copy', acodec='aac', audio_bitrate='128k', shortest=True)
                .overwrite_output()
                .run(quiet=True)
            )

        return output_path

    async def _encode_for_platform(self, input_path: Path, output_path: Path) -> Path:
        """Final encoding optimized for YouTube Shorts / Instagram Reels."""
        # YouTube Shorts / Reels specs: 1080x1920, 30fps, H.264, AAC, < 60s
        (
            ffmpeg
            .input(str(input_path))
            .output(
                str(output_path),
                vf=f'scale={self.settings.VIDEO_WIDTH}:{self.settings.VIDEO_HEIGHT}:force_original_aspect_ratio=decrease,pad={self.settings.VIDEO_WIDTH}:{self.settings.VIDEO_HEIGHT}:(ow-iw)/2:(oh-ih)/2',
                vcodec='libx264',
                preset='medium',
                crf=20,
                pix_fmt='yuv420p',
                r=self.settings.VIDEO_FPS,
                acodec='aac',
                audio_bitrate='128k',
                ar='44100',
                movflags='+faststart',
                metadata_title='Pip\'s Learning Adventures',
                metadata_artist='Pip the Penguin',
                metadata_comment='Educational content for kids',
            )
            .overwrite_output()
            .run(quiet=True)
        )

        return output_path

    async def create_thumbnail(self, video_path: Path, output_path: Path, timestamp: float = 1.0) -> Path:
        """Extract thumbnail frame from video."""
        (
            ffmpeg
            .input(str(video_path), ss=timestamp)
            .output(str(output_path), vframes=1, vf=f'scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2')
            .overwrite_output()
            .run(quiet=True)
        )
        return output_path

    async def validate_video_specs(self, video_path: Path) -> dict:
        """Validate video meets platform requirements."""
        probe = ffmpeg.probe(str(video_path))
        video_stream = next(s for s in probe['streams'] if s['codec_type'] == 'video')
        audio_stream = next((s for s in probe['streams'] if s['codec_type'] == 'audio'), None)

        return {
            "width": int(video_stream['width']),
            "height": int(video_stream['height']),
            "fps": eval(video_stream.get('r_frame_rate', '30/1')),
            "duration": float(probe['format']['duration']),
            "video_codec": video_stream['codec_name'],
            "audio_codec": audio_stream['codec_name'] if audio_stream else None,
            "file_size_mb": int(probe['format']['size']) / (1024 * 1024),
            "meets_short_specs": (
                int(video_stream['width']) == 1080 and
                int(video_stream['height']) == 1920 and
                float(probe['format']['duration']) <= 60 and
                video_stream['codec_name'] == 'h264'
            ),
        }


# Singleton instance
video_assembler_service = VideoAssemblerService()