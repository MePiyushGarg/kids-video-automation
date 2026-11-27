"""Topic ideation service - generates and manages educational topics for kids."""
import json
import random
from dataclasses import dataclass
from pathlib import Path
from typing import Optional
from app.core.config import get_settings
from app.models import Topic
from sqlalchemy import select, func
from app.core.database import get_db_session

settings = get_settings()

# Content pillars with subcategories and keywords
CONTENT_PILLARS = {
    "animals": {
        "subcategories": ["mammals", "birds", "ocean", "insects", "reptiles", "endangered", "pets", "farm"],
        "keywords": ["animal facts", "wildlife for kids", "zoo animals", "animal sounds", "habitats"],
        "question_templates": [
            "Why do {animal} have {feature}?",
            "How do {animal} {behavior}?",
            "What do {animal} eat?",
            "Where do {animal} live?",
            "Baby {animal} facts!",
        ],
    },
    "space": {
        "subcategories": ["planets", "stars", "moon", "rockets", "astronauts", "galaxies", "solar_system"],
        "keywords": ["space for kids", "astronomy for children", "planets", "stars", "rockets"],
        "question_templates": [
            "Why is the {celestial} {property}?",
            "How do {space_object} work?",
            "What is a {space_term}?",
            "Can you {action} on {planet}?",
            "Amazing {space_object} facts!",
        ],
    },
    "science": {
        "subcategories": ["physics", "chemistry", "biology", "earth", "weather", "experiments", "nature"],
        "keywords": ["science for kids", "fun experiments", "how things work", "nature facts", "weather for kids"],
        "question_templates": [
            "Why does {phenomenon} happen?",
            "How does {object} work?",
            "What makes {thing} {property}?",
            "Cool {science_topic} experiment!",
            "The science of {everyday_thing}!",
        ],
    },
    "phonics": {
        "subcategories": ["letters", "sounds", "blending", "rhyming", "sight_words", "vowels", "consonants"],
        "keywords": ["phonics for kids", "letter sounds", "learning to read", "alphabet sounds", "rhyming words"],
        "question_templates": [
            "The {letter} sound with Pip!",
            "Words that start with {letter}!",
            "Rhyming with {word_family}!",
            "Blending sounds: {word}!",
            "Sight word: {word}!",
        ],
    },
    "math": {
        "subcategories": ["counting", "addition", "shapes", "patterns", "measurement", "numbers", "subtraction"],
        "keywords": ["math for kids", "counting for kids", "shapes for kids", "numbers for children", "early math"],
        "question_templates": [
            "Count to {number} with Pip!",
            "Shapes in {place}!",
            "Adding {number} + {number}!",
            "Pattern fun with {objects}!",
            "Big and small: {comparison}!",
        ],
    },
    "habits": {
        "subcategories": ["hygiene", "manners", "routines", "kindness", "sharing", "helping", "bedtime", "healthy_eating"],
        "keywords": ["good habits for kids", "manners for children", "daily routine", "kindness for kids", "healthy habits"],
        "question_templates": [
            "Why we {habit} every day!",
            "How to {habit} like a pro!",
            "The {habit} song with Pip!",
            "Sharing is caring: {scenario}!",
            "Good morning routine with Pip!",
        ],
    },
    "stories": {
        "subcategories": ["fables", "fairy_tales", "original", "cultural", "values", "friendship", "bravery", "honesty"],
        "keywords": ["moral stories for kids", "bedtime stories", "fables for children", "stories with lessons", "kids storytelling"],
        "question_templates": [
            "The {animal} and the {animal}: A fable!",
            "Pip learns about {value}!",
            "The brave little {character}!",
            "Why {value} matters!",
            "Story time: {title}!",
        ],
    },
}

# Pre-generated topic pool (expandable via LLM)
SEED_TOPICS = [
    # Animals
    {"title": "Why Do Giraffes Have Long Necks?", "category": "animals", "subcategory": "mammals", "keywords": ["giraffe", "neck", "africa", "tall"]},
    {"title": "How Do Chameleons Change Color?", "category": "animals", "subcategory": "reptiles", "keywords": ["chameleon", "color", "camouflage", "lizard"]},
    {"title": "Baby Penguin Facts!", "category": "animals", "subcategory": "birds", "keywords": ["penguin", "baby", "chick", "antarctica"]},
    {"title": "Why Do Bees Make Honey?", "category": "animals", "subcategory": "insects", "keywords": ["bee", "honey", "hive", "pollination"]},
    {"title": "How Do Dolphins Sleep?", "category": "animals", "subcategory": "ocean", "keywords": ["dolphin", "sleep", "ocean", "marine"]},
    {"title": "What Do Elephants Use Their Trunks For?", "category": "animals", "subcategory": "mammals", "keywords": ["elephant", "trunk", "africa", "water"]},
    {"title": "Why Do Cats Purr?", "category": "animals", "subcategory": "pets", "keywords": ["cat", "purr", "pet", "happy"]},
    {"title": "How Do Butterflies Taste With Their Feet?", "category": "animals", "subcategory": "insects", "keywords": ["butterfly", "taste", "feet", "insect"]},

    # Space
    {"title": "Why Do Stars Twinkle?", "category": "space", "subcategory": "stars", "keywords": ["stars", "twinkle", "night", "sky"]},
    {"title": "How Do Rockets Fly to Space?", "category": "space", "subcategory": "rockets", "keywords": ["rocket", "space", "launch", "astronaut"]},
    {"title": "What Are Saturn's Rings Made Of?", "category": "space", "subcategory": "planets", "keywords": ["saturn", "rings", "planet", "ice"]},
    {"title": "Why Is the Sky Blue?", "category": "space", "subcategory": "earth", "keywords": ["sky", "blue", "sunlight", "atmosphere"]},
    {"title": "How Do Astronauts Eat in Space?", "category": "space", "subcategory": "astronauts", "keywords": ["astronaut", "eat", "space", "food"]},
    {"title": "What Is a Shooting Star?", "category": "space", "subcategory": "stars", "keywords": ["meteor", "shooting star", "wish", "night"]},
    {"title": "Why Does the Moon Change Shape?", "category": "space", "subcategory": "moon", "keywords": ["moon", "phases", "night", "earth"]},
    {"title": "How Hot Is the Sun?", "category": "space", "subcategory": "stars", "keywords": ["sun", "hot", "temperature", "star"]},

    # Science
    {"title": "Why Do Magnets Stick Together?", "category": "science", "subcategory": "physics", "keywords": ["magnet", "magnetic", "attract", "metal"]},
    {"title": "How Do Rainbows Form?", "category": "science", "subcategory": "physics", "keywords": ["rainbow", "light", "rain", "colors"]},
    {"title": "What Makes a Volcano Erupt?", "category": "science", "subcategory": "earth", "keywords": ["volcano", "erupt", "lava", "earth"]},
    {"title": "Why Do Leaves Change Color?", "category": "science", "subcategory": "nature", "keywords": ["leaves", "color", "autumn", "trees"]},
    {"title": "How Do Clouds Make Rain?", "category": "science", "subcategory": "weather", "keywords": ["cloud", "rain", "water", "sky"]},
    {"title": "Why Does Ice Float?", "category": "science", "subcategory": "physics", "keywords": ["ice", "float", "water", "science"]},
    {"title": "How Do Plants Drink Water?", "category": "science", "subcategory": "biology", "keywords": ["plant", "water", "roots", "grow"]},
    {"title": "What Makes Thunder and Lightning?", "category": "science", "subcategory": "weather", "keywords": ["thunder", "lightning", "storm", "sound"]},

    # Phonics
    {"title": "The Letter S Sound with Pip!", "category": "phonics", "subcategory": "letters", "keywords": ["letter s", "sound", "phonics", "snake"]},
    {"title": "Words That Start With B!", "category": "phonics", "subcategory": "letters", "keywords": ["letter b", "words", "ball", "bear"]},
    {"title": "Rhyming With -AT Family!", "category": "phonics", "subcategory": "rhyming", "keywords": ["rhyming", "at", "cat", "hat"]},
    {"title": "Blending Sounds: C-A-T!", "category": "phonics", "subcategory": "blending", "keywords": ["blending", "cat", "read", "phonics"]},
    {"title": "Sight Word: THE!", "category": "phonics", "subcategory": "sight_words", "keywords": ["sight word", "the", "read", "common"]},
    {"title": "The Letter M Sound!", "category": "phonics", "subcategory": "letters", "keywords": ["letter m", "sound", "mouse", "moon"]},
    {"title": "Vowel Power: Short A!", "category": "phonics", "subcategory": "vowels", "keywords": ["vowel", "short a", "apple", "cat"]},
    {"title": "Rhyming With -OG Family!", "category": "phonics", "subcategory": "rhyming", "keywords": ["rhyming", "og", "dog", "log"]},

    # Math
    {"title": "Count to 20 with Pip!", "category": "math", "subcategory": "counting", "keywords": ["counting", "20", "numbers", "learn"]},
    {"title": "Shapes in Nature!", "category": "math", "subcategory": "shapes", "keywords": ["shapes", "nature", "circle", "triangle"]},
    {"title": "Adding 1 + 1 = 2!", "category": "math", "subcategory": "addition", "keywords": ["addition", "math", "plus", "equals"]},
    {"title": "Pattern Fun with Blocks!", "category": "math", "subcategory": "patterns", "keywords": ["pattern", "blocks", "repeat", "sequence"]},
    {"title": "Big and Small Comparison!", "category": "math", "subcategory": "measurement", "keywords": ["big", "small", "compare", "size"]},
    {"title": "Counting by 2s!", "category": "math", "subcategory": "counting", "keywords": ["skip counting", "twos", "even", "numbers"]},
    {"title": "3D Shapes: Cube and Sphere!", "category": "math", "subcategory": "shapes", "keywords": ["3d shapes", "cube", "sphere", "geometry"]},
    {"title": "Subtraction: Taking Away!", "category": "math", "subcategory": "subtraction", "keywords": ["subtraction", "minus", "take away", "math"]},

    # Habits
    {"title": "Why We Brush Our Teeth!", "category": "habits", "subcategory": "hygiene", "keywords": ["brush teeth", "dentist", "clean", "smile"]},
    {"title": "The Sharing Song with Pip!", "category": "habits", "subcategory": "sharing", "keywords": ["sharing", "friends", "toys", "kind"]},
    {"title": "Good Morning Routine!", "category": "habits", "subcategory": "routines", "keywords": ["morning", "routine", "wake up", "ready"]},
    {"title": "Why We Say Please and Thank You!", "category": "habits", "subcategory": "manners", "keywords": ["please", "thank you", "manners", "polite"]},
    {"title": "Washing Hands Keeps Germs Away!", "category": "habits", "subcategory": "hygiene", "keywords": ["wash hands", "germs", "clean", "healthy"]},
    {"title": "Bedtime Routine with Pip!", "category": "habits", "subcategory": "bedtime", "keywords": ["bedtime", "sleep", "routine", "night"]},
    {"title": "Eating Rainbow Vegetables!", "category": "habits", "subcategory": "healthy_eating", "keywords": ["vegetables", "healthy", "eat", "colors"]},
    {"title": "Helping at Home is Fun!", "category": "habits", "subcategory": "helping", "keywords": ["help", "chores", "home", "family"]},

    # Stories
    {"title": "The Lion and the Mouse!", "category": "stories", "subcategory": "fables", "keywords": ["lion", "mouse", "fable", "kindness"]},
    {"title": "Pip Learns to Be Brave!", "category": "stories", "subcategory": "original", "keywords": ["brave", "courage", "pip", "story"]},
    {"title": "The Tortoise and the Hare!", "category": "stories", "subcategory": "fables", "keywords": ["tortoise", "hare", "slow", "steady"]},
    {"title": "Why Honesty Is Best!", "category": "stories", "subcategory": "values", "keywords": ["honesty", "truth", "lie", "character"]},
    {"title": "The Ant and the Grasshopper!", "category": "stories", "subcategory": "fables", "keywords": ["ant", "grasshopper", "work", "play"]},
    {"title": "Pip Makes a New Friend!", "category": "stories", "subcategory": "friendship", "keywords": ["friend", "friendship", "kind", "play"]},
    {"title": "The Boy Who Cried Wolf!", "category": "stories", "subcategory": "fables", "keywords": ["wolf", "lie", "truth", "shepherd"]},
    {"title": "Being Kind Makes You Strong!", "category": "stories", "subcategory": "values", "keywords": ["kind", "strong", "help", "heart"]},
]


@dataclass
class TopicCandidate:
    """A candidate topic for video generation."""
    title: str
    category: str
    subcategory: str
    keywords: list[str]


class TopicIdeationService:
    """Service for generating and managing video topics."""

    def __init__(self):
        self.settings = settings
        self._topic_pool: list[TopicCandidate] = []
        self._load_seed_topics()

    def _load_seed_topics(self) -> None:
        """Load seed topics into memory."""
        for t in SEED_TOPICS:
            self._topic_pool.append(TopicCandidate(
                title=t["title"],
                category=t["category"],
                subcategory=t["subcategory"],
                keywords=t["keywords"],
            ))

    async def get_pending_topics(self, limit: int = 10) -> list[Topic]:
        """Get topics that haven't been used yet."""
        async with get_db_session() as session:
            result = await session.execute(
                select(Topic)
                .where(Topic.status.in_(["pending", "generating"]))
                .order_by(Topic.priority.desc(), Topic.created_at.asc())
                .limit(limit)
            )
            return list(result.scalars().all())

    async def get_used_titles(self) -> set[str]:
        """Get all titles that have been used (generated or uploaded)."""
        async with get_db_session() as session:
            result = await session.execute(
                select(Topic.title).where(
                    Topic.status.in_(["generating", "ready", "scheduled", "uploaded"])
                )
            )
            return {row[0] for row in result.all()}

    async def get_recent_categories(self, days: int = 7) -> dict[str, int]:
        """Get category distribution for recent videos."""
        from datetime import datetime, timedelta
        cutoff = datetime.utcnow() - timedelta(days=days)

        async with get_db_session() as session:
            result = await session.execute(
                select(Topic.category, func.count(Topic.id))
                .where(Topic.created_at >= cutoff)
                .where(Topic.status.in_(["ready", "scheduled", "uploaded"]))
                .group_by(Topic.category)
            )
            return {row[0]: row[1] for row in result.all()}

    def select_diverse_topics(self, count: int = 2, exclude_categories: set[str] = None) -> list[TopicCandidate]:
        """Select diverse topics avoiding same category on same day."""
        if exclude_categories is None:
            exclude_categories = set()

        # Filter unused topics
        available = [t for t in self._topic_pool if t.category not in exclude_categories]

        if len(available) < count:
            # If not enough diverse topics, allow repeats but prefer different categories
            available = self._topic_pool

        # Shuffle and pick
        random.shuffle(available)
        selected = available[:count]

        return selected

    async def generate_new_topics_via_llm(self, count: int = 10) -> list[TopicCandidate]:
        """Generate new topics using LLM (placeholder for future implementation)."""
        # This would call OpenAI/Anthropic to generate fresh topics
        # For now, return empty - we have enough seed topics
        return []

    async def create_topic_records(self, candidates: list[TopicCandidate]) -> list[Topic]:
        """Create topic records in database."""
        topics = []
        async with get_db_session() as session:
            for candidate in candidates:
                topic = Topic(
                    title=candidate.title,
                    category=candidate.category,
                    subcategory=candidate.subcategory,
                    target_keywords=candidate.keywords,
                    status="pending",
                )
                session.add(topic)
                topics.append(topic)
            await session.commit()
            for t in topics:
                await session.refresh(t)
        return topics

    async def get_next_topics_for_generation(self, count: int = 2) -> list[Topic]:
        """Get the next topics to generate videos for."""
        # Check for pending topics first
        pending = await self.get_pending_topics(limit=count)
        if len(pending) >= count:
            # Mark as generating
            async with get_db_session() as session:
                for topic in pending[:count]:
                    topic.status = "generating"
                await session.commit()
            return pending[:count]

        # Need to create new topics
        used_titles = await self.get_used_titles()
        recent_cats = await self.get_recent_categories(days=3)

        # Avoid categories used in last 3 days
        exclude = {cat for cat, cnt in recent_cats.items() if cnt >= 2}

        # Filter seed pool for unused titles
        unused_candidates = [t for t in self._topic_pool if t.title not in used_titles]

        if not unused_candidates:
            # All seed topics used - would need LLM generation
            raise Exception("Topic pool exhausted! Need LLM generation.")

        selected = self.select_diverse_topics(count, exclude_categories=exclude)
        # Filter to only unused
        selected = [t for t in selected if t.title not in used_titles]

        if len(selected) < count:
            # Fill remaining from any unused
            remaining = [t for t in unused_candidates if t not in selected]
            selected.extend(remaining[:count - len(selected)])

        # Create records
        topics = await self.create_topic_records(selected[:count])

        # Mark as generating
        async with get_db_session() as session:
            for topic in topics:
                topic.status = "generating"
            await session.commit()

        return topics

    async def mark_topic_ready(self, topic_id: str, script_json: dict, video_path: str, thumbnail_path: str) -> None:
        """Mark topic as ready with generated assets."""
        async with get_db_session() as session:
            result = await session.execute(select(Topic).where(Topic.id == topic_id))
            topic = result.scalar_one_or_none()
            if topic:
                topic.status = "ready"
                topic.script_json = script_json
                topic.video_path = video_path
                topic.thumbnail_path = thumbnail_path
                await session.commit()

    async def mark_topic_scheduled(self, topic_id: str, scheduled_time: str, peak_slot: str) -> None:
        """Mark topic as scheduled for upload."""
        from datetime import datetime
        async with get_db_session() as session:
            result = await session.execute(select(Topic).where(Topic.id == topic_id))
            topic = result.scalar_one_or_none()
            if topic:
                topic.status = "scheduled"
                topic.scheduled_time = datetime.fromisoformat(scheduled_time.replace('Z', '+00:00'))
                await session.commit()

    async def mark_topic_uploaded(self, topic_id: str, youtube_id: str = None, instagram_id: str = None) -> None:
        """Mark topic as uploaded with platform IDs."""
        from datetime import datetime
        async with get_db_session() as session:
            result = await session.execute(select(Topic).where(Topic.id == topic_id))
            topic = result.scalar_one_or_none()
            if topic:
                topic.status = "uploaded"
                topic.uploaded_at = datetime.utcnow()
                if youtube_id:
                    topic.youtube_video_id = youtube_id
                if instagram_id:
                    topic.instagram_media_id = instagram_id
                await session.commit()

    async def mark_topic_failed(self, topic_id: str, error: str) -> None:
        """Mark topic as failed with error message."""
        async with get_db_session() as session:
            result = await session.execute(select(Topic).where(Topic.id == topic_id))
            topic = result.scalar_one_or_none()
            if topic:
                topic.status = "failed"
                topic.error_message = error
                await session.commit()


# Singleton instance
topic_ideation_service = TopicIdeationService()