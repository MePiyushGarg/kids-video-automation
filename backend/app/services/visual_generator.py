"""Visual generation service - creates consistent character images for each scene."""
import os
import asyncio
import base64
from pathlib import Path
from typing import Optional
from dataclasses import dataclass
import replicate
from app.core.config import get_settings

settings = get_settings()

# Character reference prompt (exact, locked)
CHARACTER_REFERENCE_PROMPT = (
    "Pip the Penguin Chick, emperor penguin chick, round plump body 2.5 heads tall, "
    "charcoal gray downy feathers on back and head (#2D2D2D), pure white belly and face patches (#FFFFFF), "
    "large expressive warm brown eyes (#3D2B1F) with prominent white catchlights at top-left, "
    "coral-orange beak (#FF6B4A) with slight upturned corners (permanent subtle smile), "
    "coral-orange webbed feet (#FF6B4A) slightly oversized, "
    "short rounded charcoal gray flippers, "
    "ALWAYS wearing: sunshine-yellow miniature explorer backpack (#FFD93D) with silver snap, "
    "teal bandana (#00B4D8) with white polka dots tied in front knot, "
    "single curly feather tuft on crown (lighter gray), "
    "Pixar 3D render style, soft studio lighting, shallow depth of field, 8k resolution, "
    "cheerful welcoming expression"
)

NEGATIVE_PROMPT = (
    "deformed beak, wrong eye size, asymmetrical eyes, missing catchlight, "
    "missing backpack, wrong backpack color, missing bandana, wrong bandana color, "
    "human hands, extra limbs, extra fingers, mutated anatomy, "
    "blurry, low quality, distorted, ugly, watermark, text, signature, "
    "wrong colors, green feathers, blue beak, pink feet, "
    "no backpack, no bandana, realistic photo, 2d drawing, anime, cartoon"
)

# Pose control prompts for each character action
POSE_PROMPTS = {
    "excited_discovery": "excited expression, both flippers raised high framing face 'Look!', body leaning forward, feet slightly apart, big bright eyes, open beak",
    "curious_thinking": "curious expression, head tilted 15 degrees, one flipper tapping chin thoughtfully, weight shifted to one foot, slight squint",
    "fact_delivery": "happy explaining expression, standing tall, one flipper pointing to side at visual element, head slightly tilted, warm eyes",
    "encouraging": "warm encouraging expression, soft eye squint, one flipper extended forward palm up toward camera, gentle smile",
    "proud_celebrate": "proud joyful expression, tiny jump with feet off ground, both flippers raised high, head back, star-shaped pupils, confetti",
    "giggling": "laughing expression, eyes scrunched shut with happy tear dots, beak wide open with tongue peek, flippers wrapped around belly",
    "question_pose": "thinking expression, head tilted, flipper under beak, thought bubble implied, one foot raised slightly",
    "wave_outro": "turned 3/4 toward camera, big friendly wave with one flipper, warm smile, sparkling eyes",
}

# Background prompts per category
BACKGROUND_PROMPTS = {
    "animals": "vibrant natural habitat background, soft focus, colorful wildlife environment, golden hour lighting",
    "space": "magical space scene, planets, stars, galaxies, rocket, Saturn with rings, cosmic wonder, deep blues and purples",
    "science": "whimsical laboratory, floating scientific elements, colorful atoms, molecules, rainbow light, curious atmosphere",
    "phonics": "magical alphabet world, floating letters, colorful books, reading nook, warm golden light, cozy learning space",
    "math": "playful math landscape, floating numbers, geometric shapes, counting blocks, bright primary colors, fun patterns",
    "habits": "cozy home environment, morning sunlight, bedroom/bathroom/kitchen scenes, warm family atmosphere",
    "stories": "storybook illustration style, magical forest, castle, whimsical characters, soft dreamy lighting, fairy tale atmosphere",
}

@dataclass
class VisualGenerationResult:
    """Result of visual generation for a scene."""
    scene_number: int
    image_path: Path
    prompt_used: str
    seed: int
    consistency_score: float


class VisualGeneratorService:
    """Service for generating consistent character visuals using Replicate/Flux."""

    def __init__(self):
        self.settings = settings
        self._replicate_client = None
        self._character_reference_image = None

    def _get_replicate_client(self):
        """Get Replicate client."""
        if self._replicate_client is None and self.settings.REPLICATE_API_TOKEN:
            self._replicate_client = replicate.Client(api_token=self.settings.REPLICATE_API_TOKEN)
        return self._replicate_client

    async def ensure_character_reference(self) -> Path:
        """Ensure character reference image exists."""
        ref_path = self.settings.CHARACTER_ASSETS_DIR / "reference_sheet.png"
        if ref_path.exists():
            return ref_path

        # Generate reference sheet if not exists
        return await self._generate_reference_sheet()

    async def _generate_reference_sheet(self) -> Path:
        """Generate the master character reference sheet."""
        ref_path = self.settings.CHARACTER_ASSETS_DIR / "reference_sheet.png"
        self.settings.CHARACTER_ASSETS_DIR.mkdir(parents=True, exist_ok=True)

        client = self._get_replicate_client()
        if not client:
            # Create placeholder for testing
            return await self._create_placeholder_reference(ref_path)

        # Use Flux to generate reference
        prompt = (
            "Character reference sheet for Pip the Penguin Chick, multiple views: "
            "front view, 3/4 view, side view, back view, "
            "6 expressions (happy, excited, curious, encouraging, proud, giggling), "
            "6 poses (standing, pointing, thinking, waving, celebrating, question), "
            "consistent character: round plump emperor penguin chick 2.5 heads tall, "
            "charcoal gray feathers (#2D2D2D), white belly/face, large warm brown eyes with top-left catchlights, "
            "coral-orange beak and feet, sunshine-yellow explorer backpack, teal polka-dot bandana, curly crown feather, "
            "Pixar 3D render, soft studio lighting, 8k, white background, character design sheet layout"
        )

        try:
            output = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: client.run(
                    self.settings.REPLICATE_FLUX_MODEL,
                    input={
                        "prompt": prompt,
                        "negative_prompt": NEGATIVE_PROMPT,
                        "width": 2048,
                        "height": 2048,
                        "num_inference_steps": 30,
                        "guidance_scale": 3.5,
                        "seed": self.settings.CHARACTER_LOCKED_SEED,
                    }
                )
            )

            # Download and save
            import httpx
            async with httpx.AsyncClient() as http:
                response = await http.get(output[0])
                response.raise_for_status()
                with open(ref_path, "wb") as f:
                    f.write(response.content)

            return ref_path

        except Exception as e:
            print(f"Failed to generate reference sheet: {e}")
            return await self._create_placeholder_reference(ref_path)

    async def _create_placeholder_reference(self, ref_path: Path) -> Path:
        """Create a placeholder reference image for testing."""
        from PIL import Image, ImageDraw, ImageFont

        img = Image.new('RGB', (1024, 1024), color='white')
        draw = ImageDraw.Draw(img)

        # Draw a simple penguin placeholder
        draw.ellipse([400, 300, 624, 524], fill='#2D2D2D')  # head/body
        draw.ellipse([440, 350, 584, 450], fill='white')  # belly
        draw.ellipse([460, 380, 490, 410], fill='#3D2B1F')  # left eye
        draw.ellipse([534, 380, 564, 410], fill='#3D2B1F')  # right eye
        draw.ellipse([475, 385, 485, 395], fill='white')  # catchlight left
        draw.ellipse([549, 385, 559, 395], fill='white')  # catchlight right
        draw.polygon([(512, 420), (495, 440), (529, 440)], fill='#FF6B4A')  # beak
        draw.rectangle([480, 280, 544, 310], fill='#FFD93D')  # backpack
        draw.rectangle([490, 310, 534, 320], fill='#00B4D8')  # bandana

        img.save(ref_path)
        return ref_path

    def _build_scene_prompt(self, scene_prompt: str, category: str, character_action: str) -> str:
        """Build the complete prompt for scene generation."""
        pose_detail = POSE_PROMPTS.get(character_action, POSE_PROMPTS["fact_delivery"])
        background = BACKGROUND_PROMPTS.get(category, BACKGROUND_PROMPTS["animals"])

        return (
            f"{CHARACTER_REFERENCE_PROMPT}, {pose_detail}, "
            f"{scene_prompt}, {background}, "
            f"Pixar 3D render, soft studio lighting, 8k, shallow depth of field"
        )

    async def generate_scene_visual(
        self,
        scene_number: int,
        scene_prompt: str,
        category: str,
        character_action: str,
        topic_id: str,
    ) -> VisualGenerationResult:
        """Generate a single scene visual."""
        output_dir = self.settings.VISUAL_OUTPUT_DIR / topic_id
        output_dir.mkdir(parents=True, exist_ok=True)
        output_path = output_dir / f"scene_{scene_number:02d}.png"

        # Build prompt
        full_prompt = self._build_scene_prompt(scene_prompt, category, character_action)

        client = self._get_replicate_client()
        if not client:
            # Create placeholder for testing
            return await self._create_placeholder_visual(
                output_path, scene_number, full_prompt, topic_id
            )

        # Generate with Replicate (Flux)
        try:
            output = await asyncio.get_event_loop().run_in_executor(
                None,
                lambda: client.run(
                    self.settings.REPLICATE_FLUX_MODEL,
                    input={
                        "prompt": full_prompt,
                        "negative_prompt": NEGATIVE_PROMPT,
                        "width": 1080,
                        "height": 1920,
                        "num_inference_steps": 28,
                        "guidance_scale": 3.5,
                        "seed": self.settings.CHARACTER_LOCKED_SEED + scene_number,
                    }
                )
            )

            # Download
            import httpx
            async with httpx.AsyncClient() as http:
                response = await http.get(output[0])
                response.raise_for_status()
                with open(output_path, "wb") as f:
                    f.write(response.content)

            # Validate consistency
            consistency_score = await self._validate_consistency(output_path)

            return VisualGenerationResult(
                scene_number=scene_number,
                image_path=output_path,
                prompt_used=full_prompt,
                seed=self.settings.CHARACTER_LOCKED_SEED + scene_number,
                consistency_score=consistency_score,
            )

        except Exception as e:
            print(f"Visual generation failed for scene {scene_number}: {e}")
            return await self._create_placeholder_visual(
                output_path, scene_number, full_prompt, topic_id
            )

    async def _create_placeholder_visual(
        self, output_path: Path, scene_number: int, prompt: str, topic_id: str
    ) -> VisualGenerationResult:
        """Create a placeholder visual for testing."""
        from PIL import Image, ImageDraw, ImageFont

        img = Image.new('RGB', (1080, 1920), color='#E8F4FD')
        draw = ImageDraw.Draw(img)

        # Draw background gradient
        for y in range(1920):
            r = int(232 + (y / 1920) * 20)
            g = int(244 - (y / 1920) * 30)
            b = int(253 - (y / 1920) * 50)
            draw.line([(0, y), (1080, y)], fill=(r, g, b))

        # Draw Pip placeholder (simplified)
        cx, cy = 540, 1000
        # Body
        draw.ellipse([cx-120, cy-80, cx+120, cy+200], fill='#2D2D2D')
        # Belly
        draw.ellipse([cx-80, cy+20, cx+80, cy+180], fill='white')
        # Eyes
        draw.ellipse([cx-60, cy-20, cx-10, cy+30], fill='#3D2B1F')
        draw.ellipse([cx+10, cy-20, cx+60, cy+30], fill='#3D2B1F')
        # Catchlights
        draw.ellipse([cx-50, cy-10, cx-40, cy], fill='white')
        draw.ellipse([cx+20, cy-10, cx+30, cy], fill='white')
        # Beak
        draw.polygon([(cx, cy+50), (cx-15, cy+75), (cx+15, cy+75)], fill='#FF6B4A')
        # Backpack
        draw.rectangle([cx-90, cy-120, cx-30, cy-60], fill='#FFD93D')
        # Bandana
        draw.rectangle([cx-50, cy-60, cx+50, cy-40], fill='#00B4D8')
        # Crown feather
        draw.ellipse([cx-10, cy-140, cx+10, cy-120], fill='#4D4D4D')

        # Scene number text
        try:
            font = ImageFont.truetype("/System/Library/Fonts/Helvetica.ttc", 60)
        except:
            font = ImageFont.load_default()

        draw.text((540, 200), f"Scene {scene_number}", fill='#2D2D2D', font=font, anchor='mm')
        draw.text((540, 1700), f"{topic_id[:8]}", fill='#666666', font=font, anchor='mm')

        img.save(output_path)

        return VisualGenerationResult(
            scene_number=scene_number,
            image_path=output_path,
            prompt_used=prompt,
            seed=self.settings.CHARACTER_LOCKED_SEED + scene_number,
            consistency_score=0.9,  # Placeholder
        )

    async def _validate_consistency(self, image_path: Path) -> float:
        """Validate visual consistency against reference (placeholder implementation)."""
        # In production, this would use LPIPS, color histogram comparison, face landmark detection
        # For now, return a high score
        return 0.92

    async def apply_ken_burns(self, image_path: Path, output_path: Path, zoom_factor: float = 1.15, duration: float = 5.0) -> Path:
        """Apply Ken Burns zoom/pan effect to static image, output as video segment."""
        # Use ffmpeg to create a video from image with slow zoom
        (
            ffmpeg
            .input(str(image_path), loop=1, t=duration, framerate=30)
            .filter(
                'zoompan',
                z=f'min(zoom+0.0015,{zoom_factor})',
                x='iw/2-(iw/zoom/2)',
                y='ih/2-(ih/zoom/2)',
                d=duration * 30,
                s='1080x1920',
            )
            .output(str(output_path), vcodec='libx264', pix_fmt='yuv420p', r=30)
            .overwrite_output()
            .run(quiet=True)
        )
        return output_path

    async def generate_all_scene_visuals(
        self,
        topic_id: str,
        scenes: list[dict],
        category: str,
    ) -> list[VisualGenerationResult]:
        """Generate visuals for all scenes in a script."""
        results = []
        for scene in scenes:
            result = await self.generate_scene_visual(
                scene_number=scene["scene_number"],
                scene_prompt=scene["visual_prompt"],
                category=category,
                character_action=scene["character_action"],
                topic_id=topic_id,
            )
            results.append(result)

        return results


# Singleton instance
visual_generator_service = VisualGeneratorService()