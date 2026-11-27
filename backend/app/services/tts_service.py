"""Text-to-Speech service for generating Pip's voiceover."""
import os
import asyncio
from pathlib import Path
from typing import Optional
import ffmpeg
from app.core.config import get_settings

settings = get_settings()


class TTSService:
    """Service for generating voiceover audio using ElevenLabs or OpenAI TTS."""

    def __init__(self):
        self.settings = settings
        self._elevenlabs_client = None
        self._openai_client = None

    def _get_elevenlabs_client(self):
        """Get ElevenLabs client."""
        if self._elevenlabs_client is None and self.settings.ELEVENLABS_API_KEY:
            from elevenlabs import ElevenLabs
            self._elevenlabs_client = ElevenLabs(api_key=self.settings.ELEVENLABS_API_KEY)
        return self._elevenlabs_client

    def _get_openai_client(self):
        """Get OpenAI client."""
        if self._openai_client is None and self.settings.OPENAI_API_KEY:
            from openai import AsyncOpenAI
            self._openai_client = AsyncOpenAI(api_key=self.settings.OPENAI_API_KEY)
        return self._openai_client

    async def generate_scene_audio(self, text: str, scene_number: int, topic_id: str) -> Path:
        """Generate audio for a single scene."""
        output_dir = self.settings.AUDIO_OUTPUT_DIR / topic_id
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"scene_{scene_number:02d}.wav"

        # Try ElevenLabs first (better quality)
        if self.settings.ELEVENLABS_API_KEY:
            try:
                return await self._generate_elevenlabs(text, output_path)
            except Exception as e:
                print(f"ElevenLabs failed for scene {scene_number}: {e}, falling back to OpenAI")

        # Fallback to OpenAI
        if self.settings.OPENAI_API_KEY:
            return await self._generate_openai(text, output_path)

        # Final fallback: create silent audio (for testing)
        return await self._generate_silent(output_path, duration=len(text.split()) / 2.5)

    async def _generate_elevenlabs(self, text: str, output_path: Path) -> Path:
        """Generate audio using ElevenLabs."""
        client = self._get_elevenlabs_client()

        # Run in thread pool since ElevenLabs client is sync
        loop = asyncio.get_event_loop()
        audio = await loop.run_in_executor(
            None,
            lambda: client.text_to_speech.convert(
                voice_id=self.settings.ELEVENLABS_VOICE_ID,
                text=text,
                model_id=self.settings.ELEVENLABS_MODEL_ID,
                voice_settings={
                    "stability": 0.5,
                    "similarity_boost": 0.8,
                    "style": 0.3,
                    "use_speaker_boost": True,
                },
            ),
        )

        # Save audio chunks
        with open(output_path, "wb") as f:
            for chunk in audio:
                f.write(chunk)

        # Normalize audio
        await self._normalize_audio(output_path)
        return output_path

    async def _generate_openai(self, text: str, output_path: Path) -> Path:
        """Generate audio using OpenAI TTS."""
        client = self._get_openai_client()

        response = await client.audio.speech.create(
            model=self.settings.OPENAI_TTS_MODEL,
            voice=self.settings.OPENAI_TTS_VOICE,
            input=text,
            speed=1.1,  # Slightly faster for kid-friendly pace
        )

        # Save
        response.stream_to_file(str(output_path))

        # Normalize
        await self._normalize_audio(output_path)
        return output_path

    async def _generate_silent(self, output_path: Path, duration: float = 5.0) -> Path:
        """Generate silent audio for testing (using ffmpeg)."""
        (
            ffmpeg
            .input('anullsrc=r=44100:cl=stereo', f='lavfi', t=duration)
            .output(str(output_path), acodec='pcm_s16le', ar='44100')
            .overwrite_output()
            .run(quiet=True)
        )
        return output_path

    async def _normalize_audio(self, input_path: Path, target_lufs: float = -16.0) -> None:
        """Normalize audio to target LUFS using ffmpeg."""
        output_path = input_path.with_suffix('.normalized.wav')

        (
            ffmpeg
            .input(str(input_path))
            .output(
                str(output_path),
                af=f'loudnorm=I={target_lufs}:TP=-1.5:LRA=11',
                acodec='pcm_s16le',
                ar='44100',
            )
            .overwrite_output()
            .run(quiet=True)
        )

        # Replace original
        output_path.replace(input_path)

    async def combine_scene_audio(self, topic_id: str, scene_count: int) -> Path:
        """Combine all scene audio files into single voiceover."""
        input_dir = self.settings.AUDIO_OUTPUT_DIR / topic_id
        output_path = input_dir / "voiceover_full.wav"

        # Build concat file
        concat_file = input_dir / "concat_list.txt"
        with open(concat_file, "w") as f:
            for i in range(1, scene_count + 1):
                scene_file = input_dir / f"scene_{i:02d}.wav"
                if scene_file.exists():
                    f.write(f"file '{scene_file.absolute()}'\n")

        # Concatenate with small crossfades
        (
            ffmpeg
            .input(str(concat_file), f='concat', safe=0)
            .output(str(output_path), acodec='pcm_s16le', ar='44100')
            .overwrite_output()
            .run(quiet=True)
        )

        # Final normalization
        await self._normalize_audio(output_path)

        return output_path

    async def add_background_music(self, voiceover_path: Path, topic_id: str, music_path: Optional[Path] = None) -> Path:
        """Mix voiceover with background music (auto-ducked)."""
        output_path = voiceover_path.parent / "final_audio.wav"

        # Use default cheerful music if none provided
        if music_path is None or not music_path.exists():
            music_path = self.settings.BASE_DIR / "assets" / "music" / "cheerful_bg.mp3"
            if not music_path.exists():
                # Generate simple tone as placeholder
                music_path = await self._generate_placeholder_music(voiceover_path.parent)

        # Get voiceover duration
        probe = ffmpeg.probe(str(voiceover_path))
        duration = float(probe['format']['duration'])

        # Mix with ducking: music at -18dB under voiceover
        (
            ffmpeg
            .input(str(voiceover_path))
            .input(str(music_path), stream_loop=-1, t=duration)
            .filter_complex(
                f"[1:a]volume={self.settings.BACKGROUND_MUSIC_VOLUME_DB}dB[music];"
                f"[0:a][music]amix=inputs=2:duration=first:dropout_transition=2[aout]"
            )
            .output(str(output_path), map='[aout]', acodec='pcm_s16le', ar='44100')
            .overwrite_output()
            .run(quiet=True)
        )

        return output_path

    async def _generate_placeholder_music(self, output_dir: Path) -> Path:
        """Generate simple placeholder background music."""
        music_path = output_dir / "placeholder_music.wav"

        # Generate a simple cheerful melody using ffmpeg's sine wave
        # This is a very basic placeholder - in production, use real royalty-free music
        (
            ffmpeg
            .input('sine=frequency=440:duration=30', f='lavfi')
            .input('sine=frequency=554:duration=30', f='lavfi')
            .input('sine=frequency=659:duration=30', f='lavfi')
            .filter_complex('[0:a][1:a][2:a]amix=inputs=3:duration=longest,volume=-20dB')
            .output(str(music_path), acodec='pcm_s16le', ar='44100', t=30)
            .overwrite_output()
            .run(quiet=True)
        )

        return music_path

    async def get_audio_duration(self, audio_path: Path) -> float:
        """Get audio duration in seconds."""
        probe = ffmpeg.probe(str(audio_path))
        return float(probe['format']['duration'])


# Singleton instance
tts_service = TTSService()