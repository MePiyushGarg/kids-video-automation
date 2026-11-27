# Master Character Profile: "Pip the Learning Penguin"

## Character Overview
**Name:** Pip  
**Species:** Emperor Penguin Chick (stylized, Pixar-style)  
**Age Appearance:** ~4-5 years old (kid-relatable)  
**Personality:** Curious, cheerful, warm, encouraging, slightly clumsy but endearing  
**Role:** Best learning buddy — explores the world alongside the viewer

---

## Visual Design Specifications (Locked for Consistency)

### Core Physical Traits
| Attribute | Specification |
|-----------|---------------|
| **Body Shape** | Round, plump chick — height ~2.5 heads tall, soft pear shape |
| **Feathers** | Downy soft texture; charcoal gray back/head, pure white belly/face |
| **Eyes** | **Large, expressive** — 35% of face height; warm dark brown irises with prominent white catchlights (always top-left); subtle eyelashes on upper lid |
| **Beak** | Bright coral-orange, slightly upturned at corners (permanent subtle smile); small black nostrils |
| **Feet** | Coral-orange, webbed, slightly oversized (cute factor); three toes visible |
| **Flippers** | Short, rounded, charcoal gray; expressive — used for gestures (thumbs-up, wave, thinking tap) |

### Signature Outfit (ALWAYS WORN)
| Item | Specification |
|------|---------------|
| **Backpack** | Miniature **sunshine-yellow** explorer backpack; rounded rectangle; single flap with silver snap; tiny side pocket; sits high on back (doesn't obscure face) |
| **Neck Accessory** | **Teal bandana** tied loosely in front knot; subtle white polka dots; ends drape over yellow backpack strap |
| **Head Accent** | Single **curly feather tuft** on crown (slightly lighter gray) — bounces with movement |

### Color Palette (Hex Locked)
| Role | Hex | Usage |
|------|-----|-------|
| Charcoal Feathers | `#2D2D2D` | Back, head, flippers |
| White Belly/Face | `#FFFFFF` | Front, eye patches |
| Coral Orange | `#FF6B4A` | Beak, feet |
| Sunshine Yellow | `#FFD93D` | Backpack |
| Teal Bandana | `#00B4D8` | Bandana base |
| Bandana Dots | `#FFFFFF` | Polka dots |
| Eye Brown | `#3D2B1F` | Iris |
| Catchlight | `#FFFFFF` | Eye highlight (top-left) |
| Blush | `#FFB3C6` | Cheeks (subtle, when excited) |

---

## Facial Expression Library (Reference States)

| Expression | Eyes | Beak | Flippers | Use Case |
|------------|------|------|----------|----------|
| **Default Happy** | Wide, bright, catchlights sharp | Slight upturn | Relaxed at sides | Neutral narration |
| **Excited Discovery** | Extra wide, sparkle lines | Open "O" shape | Raised high, wiggling | Hook / big reveal |
| **Curious/Thinking** | Slightly squinted, one brow up | Closed, tilted | One flipper tapping chin | Question pose |
| **Encouraging** | Soft, warm, slight squint | Gentle smile | One flipper forward (palm up) | "You can do it!" |
| **Giggling** | Scrunched shut, tear dots | Wide open, tongue peek | Wrapped around belly | Fun facts / jokes |
| **Proud/Celebrate** | Star-shaped pupils | Wide grin | Both flippers raised high | End screen / correct answer |

---

## Pose & Gesture Library (Per-Scene Composition)

| Scene Type | Body Posture | Flipper Gesture | Environment Integration |
|------------|--------------|-----------------|------------------------|
| **Intro/Hook** | Leaning forward, feet slightly apart | Both flippers framing face ("Look!") | Pop into frame from side |
| **Fact Delivery** | Standing tall, slight head tilt | One flipper pointing to visual | Visual appears beside Pip |
| **Question to Viewer** | Head tilted 15°, weight on one foot | Flipper under beak (thinking) | Thought bubble appears |
| **Transition** | Mid-hop / waddle step | Flippers swinging naturally | Background cross-fades |
| **Celebration** | Tiny jump, feet leave ground | Flippers wide, head back | Confetti / sparkles burst |
| **Outro/Wave** | Turned 3/4 toward camera | One flipper big wave | Fade to logo |

---

## Technical Consistency Implementation

### Reference Sheet (Single Source of Truth)
```
character_assets/
├── reference_sheet.png          # 2048x2048: Front, 3/4, Side, Back, Expressions (6), Poses (6)
├── reference_sheet_prompt.md    # Exact prompt used to generate reference
├── seed_lock.txt                # Fixed seed for base model (if using Flux/SD)
├── ip_adapter_embedding.bin     # IP-Adapter face embedding (if using ComfyUI/Replicate)
├── character_urn.txt            # Replicate/Flux model URN + version hash
└── color_swatch.png             # 512x512 palette verification
```

### Generation Pipeline (Code-Enforced)
```python
# Every scene generation MUST use:
SCENE_PROMPT_TEMPLATE = """
{character_reference} + {scene_specific_prompt}
Character: Pip the Penguin Chick, {EXACT_VISUAL_DESCRIPTION_FROM_ABOVE}
Outfit: Yellow backpack, teal polka-dot bandana, curly crown feather
Style: Pixar 3D render, soft studio lighting, 8k, shallow depth of field
Consistency: IDENTICAL facial features, proportions, colors — ONLY pose/background changes
Negative: deformed beak, wrong eye size, missing backpack, wrong colors, human hands, extra limbs
"""

# API Call Pattern (Replicate/Flux/Ideogram):
generate_image(
    prompt=SCENE_PROMPT_TEMPLATE.format(
        character_reference="<IP_ADAPTER_REF_OR_IMAGE_URL>",
        scene_specific_prompt="Pip standing in space station, pointing at Saturn, excited expression"
    ),
    seed=LOCKED_SEED,  # For base consistency
    ip_adapter_scale=0.8,  # High fidelity to reference
    controlnet_pose="openpose_reference.png"  # For pose control
)
```

### Quality Gates (Automated Validation)
1. **Color Histogram Check** — Beak/feet/backpack/bandana within ±5% HSV of locked values
2. **Face Landmark Check** — Eye position/size ratio within 3% of reference
3. **Outfit Presence** — CLIP classifier confirms backpack + bandana visible
4. **Consistency Score** — LPIPS < 0.15 vs reference sheet front view

---

## Voice Profile (TTS Configuration)
| Parameter | Value |
|-----------|-------|
| **Voice ID** | ElevenLabs: `pNInz6obpgDQGcFmaJgB` (Adam) → pitch +15%, stability 0.5, similarity 0.8 |
| **Alternative** | OpenAI TTS: `onyx` → speed 1.1 |
| **Tone** | Warm, slightly higher pitch, clear articulation, gentle enthusiasm |
| **Pacing** | 155 wpm (kid-friendly), slight pauses at commas |
| **Catchphrases** | "Waddle over here!" · "Flipper-tastic!" · "Let's discover together!" |

---

## Brand Integration Rules
- **Never** show Pip without backpack + bandana
- **Never** change feather colors or eye structure
- **Always** include catchlight at top-left of eyes
- **Always** render at 1080x1920 (9:16) for final video frames
- **Safe zone**: Keep face/backpack within center 80% (title safe)