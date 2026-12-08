"""
Style Pack #2: Ghibli Golden Hour Meadow (Warm Sunset).
Sun from upper-left, cool lavender shadows, warm peach rim light, muted red pinafore.
Demonstrates instant style switching across the exact same character rig.
"""

from . import StylePack

STYLE = StylePack(
    name="ghibli_golden",
    title="Ghibli Golden Hour (Warm Sunset)",
    description="Warm golden-hour meadow: pastel sky-to-cream horizon, cool lavender cel shadows, warm peach lit edges, and muted crimson pinafore.",
    sun_side="left",
    guide_notes=[
        "Golden sun sits upper-left: warm peach rim light on left-facing contours, cool lavender cel shadows on right.",
        "Chestnut hair and muted red outfit stay grounded with one crisp shadow tone and one warm highlight band.",
    ],
    skin_base=(248, 224, 204),
    skin_shadow=(214, 194, 202),
    skin_rim=(255, 238, 214),
    skin_blush=(240, 148, 134),
    sclera_shadow=(212, 206, 224),
    hair_base=(110, 65, 43),
    hair_shadow=(68, 46, 54),
    hair_sheen=(168, 108, 72),
    hair_rim=(246, 198, 146),
    coat_base=(168, 72, 74),
    coat_shadow=(106, 56, 76),
    coat_hood_in=(244, 236, 222),
    coat_rim=(236, 148, 126),
    sky_haze_l=(248, 224, 186),
    sky_mid=(232, 234, 226),
    sky_sun_r=(198, 222, 240),
    cloud_shade=(224, 214, 220),
    cloud_lit=(255, 248, 236),
    hill_far=(168, 180, 194),
    hill_mid=(132, 152, 156),
    forest_deep=(68, 86, 76),
    leaf_shadow=(62, 92, 72),
    leaf_mid=(106, 142, 82),
    leaf_sun=(188, 194, 96),
    leaf_rim=(250, 230, 156),
    grass_dark=(74, 106, 68),
    grass_mid=(124, 156, 82),
    grass_lit=(212, 212, 114),
)
