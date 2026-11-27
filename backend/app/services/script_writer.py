"""Script writing service - generates engaging kid-friendly scripts with scenes."""
import json
import re
from dataclasses import dataclass, asdict
from typing import Optional
from app.core.config import get_settings

settings = get_settings()

# Character profile for prompting
CHARACTER_PROFILE = """
CHARACTER: Pip the Penguin Chick
- Appearance: Round, plump emperor penguin chick (~2.5 heads tall), charcoal gray back/head, pure white belly/face, large expressive warm brown eyes with top-left catchlights, coral-orange beak (slight upturn = smile), coral-orange webbed feet, short rounded flippers
- Outfit: ALWAYS wears sunshine-yellow miniature explorer backpack with silver snap, teal bandana with white polka dots tied in front knot, single curly feather tuft on crown
- Personality: Curious, cheerful, warm, encouraging, slightly clumsy but endearing
- Voice: Warm, slightly higher pitch, clear articulation, gentle enthusiasm, 155 wpm
- Catchphrases: "Waddle over here!", "Flipper-tastic!", "Let's discover together!"
"""

SCENE_STRUCTURE = """
VIDEO STRUCTURE (7 scenes, 30-55 seconds total):
Scene 1 (HOOK - 4-5s): Pip appears with BIG energy, asks hook question, teases answer
Scene 2 (INTRO - 4-5s): Pip introduces topic with enthusiasm, shows visual
Scene 3-5 (CONTENT - 4-6s each): 3 core facts/explanations, one per scene, Pip demonstrates/points
Scene 6 (INTERACTION - 4-5s): Pip asks viewer a question, encourages comment
Scene 7 (OUTRO - 3-4s): Pip summarizes, says catchphrase, waves, subscribe prompt
"""

SCRIPT_PROMPT_TEMPLATE = """You are writing a script for "Pip's Learning Adventures" - a YouTube Shorts/Instagram Reels channel for kids ages 3-8.

{character_profile}

{scene_structure}

TOPIC: {title}
CATEGORY: {category}
KEYWORDS: {keywords}

REQUIREMENTS:
1. Language: Natural, cheerful, clear American English - simple but not babyish
2. Hook: First 3 seconds MUST grab attention (question, wow fact, or visual surprise)
3. Educational value: Each content scene teaches ONE clear concept
4. Character actions: Specific gestures from pose library (pointing, thinking, excited, wave)
5. Visual prompts: Detailed, consistent character description + scene-specific background
6. Kid-safe: Zero scary/intense language, all facts pre-verified
7. Word count: ~130-160 words total (30-55 seconds at 155 wpm)
8. CTA: End with question to spark comments + "Subscribe for more adventures!"

OUTPUT FORMAT (JSON only, no markdown):
{{
  "scenes": [
    {{
      "scene_number": 1,
      "duration_seconds": 5,
      "visual_prompt": "Pip the Penguin Chick, [EXACT character description from profile], excited expression, flippers framing face 'Look!', popping into frame from left, colorful question mark background, soft studio lighting, Pixar 3D render, 8k",
      "voiceover": "Waddle over here! Did you know [hook question]? Let's find out together!",
      "character_action": "excited_discovery",
      "on_screen_text": "Did you know?"
    }},
    ...
  ],
  "total_estimated_duration": 42,
  "word_count": 145,
  "seo_title": "Why Do Stars Twinkle? | Space Facts for Kids 🐧 #shorts",
  "seo_description": "Pip discovers why stars twinkle! 🌟 Learn with Pip every day at 8:30 AM & 4 PM EST. Like & Subscribe! #PipThePenguin #KidsLearning #SpaceForKids #FunFacts",
  "seo_tags": ["kids learning", "educational videos for kids", "fun facts for children", "space for kids", "why stars twinkle", "preschool learning", "kindergarten education", "Pip the Penguin", "daily shorts for kids", "safe kids content", "astronomy for kids", "science for kids", "YouTube Kids", "educational cartoons", "children education", "fun science", "amazing facts", "curious kids", "learn with Pip", "smart kids"],
  "seo_hashtags": ["#PipThePenguin", "#KidsLearning", "#SpaceForKids", "#FunFacts", "#Shorts"],
  "instagram_caption": "Why do stars twinkle? ✨ Pip just learned it's because Earth's atmosphere bends starlight! The atmosphere acts like a wobbly lens making stars dance! 🌟 What's YOUR favorite thing about space? Comment below! 👇 Follow for daily learning adventures! 🐧🎒 #PipThePenguin #KidsLearning #SpaceForKids #FunFacts #ScienceForKids #PreschoolLearning #STEMForKids #CuriousKids #EducationalContent #ParentingTips #KidsActivities #LearnOnReels #Edutainment #DailyFacts #Wonder",
  "instagram_hashtags": ["#PipThePenguin", "#KidsLearning", "#SpaceForKids", "#FunFacts", "#ScienceForKids", "#PreschoolLearning", "#STEMForKids", "#CuriousKids", "#EducationalContent", "#ParentingTips", "#KidsActivities", "#LearnOnReels", "#Edutainment", "#DailyFacts", "#Wonder", "#AstronomyForKids", "#NightSky", "#TwinkleTwinkle", "#SpaceLove", "#LittleExplorer", "#MontessoriAtHome", "#Homeschooling", "#EarlyLearning", "#MomLife", "#DadLife", "#TeacherLife", "#KidsContent", "#SafeForKids", "#WholesomeContent", "#FamilyFriendly"]
}}


WRITE THE SCRIPT NOW:"""


@dataclass
class Scene:
    scene_number: int
    duration_seconds: int
    visual_prompt: str
    voiceover: str
    character_action: str
    on_screen_text: str


@dataclass
class ScriptOutput:
    scenes: list[Scene]
    total_estimated_duration: int
    word_count: int
    seo_title: str
    seo_description: str
    seo_tags: list[str]
    seo_hashtags: list[str]
    instagram_caption: str
    instagram_hashtags: list[str]


class ScriptWriterService:
    """Service for generating video scripts using LLM."""

    def __init__(self):
        self.settings = settings
        self._client = None

    def _get_llm_client(self):
        """Get LLM client (OpenAI or Anthropic)."""
        if self._client is None:
            if self.settings.OPENAI_API_KEY:
                from openai import AsyncOpenAI
                self._client = AsyncOpenAI(api_key=self.settings.OPENAI_API_KEY)
            elif self.settings.ANTHROPIC_API_KEY:
                from anthropic import AsyncAnthropic
                self._client = AsyncAnthropic(api_key=self.settings.ANTHROPIC_API_KEY)
        return self._client

    def _build_prompt(self, title: str, category: str, keywords: list[str]) -> str:
        """Build the script generation prompt."""
        return SCRIPT_PROMPT_TEMPLATE.format(
            character_profile=CHARACTER_PROFILE,
            scene_structure=SCENE_STRUCTURE,
            title=title,
            category=category,
            keywords=", ".join(keywords),
        )

    def _parse_llm_response(self, response_text: str) -> ScriptOutput:
        """Parse LLM response into ScriptOutput."""
        # Extract JSON from response
        json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
        if not json_match:
            raise ValueError("No JSON found in LLM response")

        data = json.loads(json_match.group())

        scenes = [Scene(**s) for s in data["scenes"]]

        return ScriptOutput(
            scenes=scenes,
            total_estimated_duration=data["total_estimated_duration"],
            word_count=data["word_count"],
            seo_title=data["seo_title"],
            seo_description=data["seo_description"],
            seo_tags=data["seo_tags"],
            seo_hashtags=data["seo_hashtags"],
            instagram_caption=data["instagram_caption"],
            instagram_hashtags=data["instagram_hashtags"],
        )

    async def generate_script(self, title: str, category: str, keywords: list[str]) -> ScriptOutput:
        """Generate a complete script for a topic."""
        client = self._get_llm_client()
        prompt = self._build_prompt(title, category, keywords)

        if self.settings.OPENAI_API_KEY and client:
            response = await client.chat.completions.create(
                model=self.settings.OPENAI_LLM_MODEL,
                messages=[
                    {"role": "system", "content": "You are an expert kids' educational content writer. Output ONLY valid JSON."},
                    {"role": "user", "content": prompt},
                ],
                temperature=0.7,
                max_tokens=3000,
                response_format={"type": "json_object"},
            )
            response_text = response.choices[0].message.content

        elif self.settings.ANTHROPIC_API_KEY and client:
            response = await client.messages.create(
                model=self.settings.ANTHROPIC_MODEL,
                max_tokens=3000,
                temperature=0.7,
                system="You are an expert kids' educational content writer. Output ONLY valid JSON.",
                messages=[{"role": "user", "content": prompt}],
            )
            response_text = response.content[0].text

        else:
            # Fallback: generate template script without LLM
            return self._generate_fallback_script(title, category, keywords)

        return self._parse_llm_response(response_text)

    def _generate_fallback_script(self, title: str, category: str, keywords: list[str]) -> ScriptOutput:
        """Generate a basic script without LLL (for testing/fallback)."""
        # Category-specific templates
        category_hooks = {
            "animals": "Did you know [animal] can [amazing fact]?",
            "space": "Have you ever wondered why [space phenomenon]?",
            "science": "What makes [everyday thing] work like magic?",
            "phonics": "Can you make the [letter] sound with Pip?",
            "math": "Let's count [fun objects] together!",
            "habits": "Why do we [daily habit] every single day?",
            "stories": "Once upon a time, [character] learned [lesson]...",
        }

        hook = category_hooks.get(category, "Want to learn something amazing?")

        scenes = [
            Scene(
                scene_number=1,
                duration_seconds=5,
                visual_prompt=f"Pip the Penguin Chick, charcoal gray feathers, white belly, large warm brown eyes with top-left catchlights, coral-orange beak and feet, sunshine-yellow explorer backpack, teal polka-dot bandana, curly crown feather, excited expression, flippers framing face, popping into frame, colorful {category} background, Pixar 3D render, 8k",
                voiceover=f"Waddle over here! {hook} Let's discover together!",
                character_action="excited_discovery",
                on_screen_text="Let's Learn!",
            ),
            Scene(
                scene_number=2,
                duration_seconds=5,
                visual_prompt=f"Pip the Penguin Chick, [same character details], curious expression, head tilted, one flipper pointing to floating {category} illustration, magical learning environment, soft lighting, Pixar 3D",
                voiceover=f"Pip is so excited to share this with you! {title.replace('?', '').replace('!', '')} is totally flipper-tastic!",
                character_action="curious_thinking",
                on_screen_text=title[:30],
            ),
            Scene(
                scene_number=3,
                duration_seconds=5,
                visual_prompt=f"Pip the Penguin Chick, [same character details], happy explaining, flipper demonstrating, {keywords[0] if keywords else category} visual beside Pip, bright colors",
                voiceover=f"Here's the cool part: {keywords[0] if keywords else 'this amazing fact'} works like this!",
                character_action="fact_delivery",
                on_screen_text=f"Fact 1: {keywords[0] if keywords else 'Amazing!'}",
            ),
            Scene(
                scene_number=4,
                duration_seconds=5,
                visual_prompt=f"Pip the Penguin Chick, [same character details], excited, flippers wide, {keywords[1] if len(keywords) > 1 else 'fun visual'} animation, sparkle effects",
                voiceover=f"And did you know? {keywords[1] if len(keywords) > 1 else 'Another wow fact'}!",
                character_action="excited_discovery",
                on_screen_text=f"Fact 2: {keywords[1] if len(keywords) > 1 else 'Wow!'}",
            ),
            Scene(
                scene_number=5,
                duration_seconds=5,
                visual_prompt=f"Pip the Penguin Chick, [same character details], thoughtful, flipper on chin, {keywords[2] if len(keywords) > 2 else 'final fact'} visual, gentle glow",
                voiceover=f"One more amazing thing: {keywords[2] if len(keywords) > 2 else 'Final fun fact'}!",
                character_action="curious_thinking",
                on_screen_text=f"Fact 3: {keywords[2] if len(keywords) > 2 else 'Incredible!'}",
            ),
            Scene(
                scene_number=6,
                duration_seconds=5,
                visual_prompt=f"Pip the Penguin Chick, [same character details], encouraging, one flipper forward palm up, looking at camera warmly, speech bubble with question",
                voiceover=f"What do YOU think? Tell Pip in the comments!",
                character_action="encouraging",
                on_screen_text="What do you think?",
            ),
            Scene(
                scene_number=7,
                duration_seconds=4,
                visual_prompt=f"Pip the Penguin Chick, [same character details], proud celebration, tiny jump, flippers high, confetti burst, logo animation, subscribe button",
                voiceover=f"Flipper-tastic learning today! Subscribe for more adventures with Pip! Waddle on over next time!",
                character_action="proud_celebrate",
                on_screen_text="Subscribe! 🐧",
            ),
        ]

        total_duration = sum(s.duration_seconds for s in scenes)
        word_count = sum(len(s.voiceover.split()) for s in scenes)

        # Generate SEO
        seo_title = f"{title} | {category.title()} for Kids 🐧 #shorts"
        if len(seo_title) > 60:
            seo_title = f"{title[:45]}... | Kids 🐧 #shorts"

        seo_description = f"Pip discovers {title.lower()}! 🎒 Learn with Pip every day at 8:30 AM & 4 PM EST. Like & Subscribe! #PipThePenguin #KidsLearning #{category.title()}ForKids #FunFacts #Educational"

        base_tags = [
            "kids learning", "educational videos for kids", "fun facts for children",
            f"{category} for kids", "preschool learning", "kindergarten education",
            "Pip the Penguin", "daily shorts for kids", "safe kids content",
            "YouTube Kids", "educational cartoons", "children education"
        ]
        specific_tags = [k.replace("_", " ") for k in keywords[:5]]
        seo_tags = (base_tags + specific_tags)[:20]

        seo_hashtags = ["#PipThePenguin", "#KidsLearning", f"#{category.title()}ForKids", "#FunFacts", "#Shorts"]

        instagram_caption = f"{hook} 🤔\n\nPip just learned {title.lower().replace('?', '').replace('!', '')}! {keywords[0] if keywords else 'So cool'}! 🐧✨\n\n💬 What should Pip discover tomorrow? Comment below!\n\n🔔 Follow for daily learning adventures!\n\n#PipThePenguin #KidsLearning #{category.title()}ForKids #FunFacts #Educational #PreschoolLearning #STEMForKids #CuriousKids #Edutainment #DailyFacts #Wonder #ParentingTips #KidsActivities #LearnOnReels #MomLife #DadLife #TeacherLife #KidsContent #SafeForKids #WholesomeContent #FamilyFriendly #AstronomyForKids #NightSky #SpaceLove #LittleExplorer #MontessoriAtHome #Homeschooling #EarlyLearning"

        instagram_hashtags = [
            "#PipThePenguin", "#KidsLearning", f"#{category.title()}ForKids", "#FunFacts", "#Educational",
            "#PreschoolLearning", "#STEMForKids", "#CuriousKids", "#Edutainment", "#DailyFacts", "#Wonder",
            "#ParentingTips", "#KidsActivities", "#LearnOnReels", "#MomLife", "#DadLife", "#TeacherLife",
            "#KidsContent", "#SafeForKids", "#WholesomeContent", "#FamilyFriendly", "#AstronomyForKids",
            "#NightSky", "#SpaceLove", "#LittleExplorer", "#MontessoriAtHome", "#Homeschooling", "#EarlyLearning"
        ]

        return ScriptOutput(
            scenes=scenes,
            total_estimated_duration=total_duration,
            word_count=word_count,
            seo_title=seo_title,
            seo_description=seo_description,
            seo_tags=seo_tags,
            seo_hashtags=seo_hashtags,
            instagram_caption=instagram_caption,
            instagram_hashtags=instagram_hashtags,
        )

    def script_to_dict(self, script: ScriptOutput) -> dict:
        """Convert script to dictionary for storage."""
        return {
            "scenes": [asdict(s) for s in script.scenes],
            "total_estimated_duration": script.total_estimated_duration,
            "word_count": script.word_count,
            "seo_title": script.seo_title,
            "seo_description": script.seo_description,
            "seo_tags": script.seo_tags,
            "seo_hashtags": script.seo_hashtags,
            "instagram_caption": script.instagram_caption,
            "instagram_hashtags": script.instagram_hashtags,
        }


# Singleton instance
script_writer_service = ScriptWriterService()