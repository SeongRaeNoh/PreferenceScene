from __future__ import annotations


PAL = {
    "cool_neutral": dict(wall="#dfe4e8", acc=["#9eabb7", "#d3d9de", "#66727e"], rug="#8e99a3", curtain="#e9edf0",
                         wash=[0.4, 1.0], surf=("wash", 0.25, 1.3), carpet="#a9b2ba", sat=0.8),
    "warm_earth": dict(wall="#e8d2b4", acc=["#b5582f", "#c99a3f", "#7a4a2c"], rug="#9c4f2c", curtain="#d9b48a",
                       wash=[1.1, 1.0], surf=None, carpet="#b08a64", sat=1.0),
    "pastel": dict(wall="#f3dbe1", acc=["#a8dcc8", "#c8b8ec", "#b3cdee"], rug="#f0c8d4", curtain="#f6e8ec",
                   wash=[0.55, 1.2], surf=("paint", 0.3, 1.8), carpet="#efd9df", sat=1.0),
    "monochrome": dict(wall="#f2f2f0", acc=["#2b2b2b", "#9a9a9a", "#e8e8e8"], rug="#262626", curtain="#3a3a3a",
                       wash=[0.1, 0.85], surf=("wash", 0.04, 1.9), carpet="#8c8c8c", sat=0.0),
    "pastel_accent": dict(wall="#f7f3f3", acc=["#f0b8c8", "#a8dcc8", "#c8b8ec"], rug="#f0c8d4", curtain="#f6e8ec",
                          wash=[0.55, 1.2], surf=None, carpet="#efd9df", sat=1.0),
    "mono_soft": dict(wall="#efeeea", acc=["#d6d3cc", "#b9b6b0", "#e9e3d6"], rug="#cfcac0", curtain="#eeebe5",
                      wash=[0.45, 1.1], surf=("wash", 0.15, 1.5), carpet="#cfcbc3", sat=0.3),
    "black_white": dict(wall="#f7f7f7", acc=["#151515", "#f5f5f5", "#6a6a6a"], rug="#1a1a1a", curtain="#f2f2f2",
                        wash=[0.1, 0.6], surf=("wash", 0.04, 1.9), carpet="#3a3a3a", sat=0.0),
    "jewel": dict(wall="#1f4d3f", acc=["#22408f", "#8c1d3d", "#5b2f7d"], rug="#6e1f3a", curtain="#2a3f7a",
                  wash=[0.9, 0.6], surf=("paint", 1.0, 0.55), carpet="#3a2a5a", sat=1.2, metal="brass"),
    "jewel_gold": dict(wall="#16404f", acc=["#1f6b52", "#c9a227", "#7a1f3d"], rug="#1f6b52", curtain="#7a1f3d",
                       wash=[0.9, 0.6], surf=("paint", 1.2, 0.5), carpet="#1f4a52", sat=1.2, metal="gold"),
    "neutral": dict(wall="#ede5d8", acc=["#d8ccb8", "#b0a38e", "#8f8577"], rug="#c9bda8", curtain="#efe8dc",
                    wash=[0.85, 1.05], surf=("wash", 0.5, 1.3), carpet="#cdc2ae", sat=0.7),
    "cool_blue": dict(wall="#d5e1ea", acc=["#2e4a6e", "#8fb0c8", "#5f6f7c"], rug="#3c5677", curtain="#c9d8e4",
                      wash=[0.4, 0.95], surf=("paint", 0.3, 1.3), carpet="#6f8399", sat=1.0),
    "ocean": dict(wall="#bfe3e4", acc=["#1f7a80", "#1e3a5f", "#8fd0d0"], rug="#1f7a80", curtain="#d8eeee",
                  wash=[0.4, 1.0], surf=("paint", 0.5, 1.3), carpet="#5c9ea3", sat=1.0),
    "moody_dark": dict(wall="#2e3338", acc=["#1e2b36", "#2f4a3a", "#8a6d3b"], rug="#24303a", curtain="#2a2f36",
                       wash=[0.8, 0.55], surf=("paint", 0.4, 0.35), carpet="#2c3238", sat=0.8),
    "bold_primary": dict(wall="#f6f2e8", acc=["#1f5fbf", "#d7262e", "#f2c12e"], rug="#d7262e", curtain="#f2c12e",
                         wash=[0.8, 1.1], surf=None, carpet="#1f5fbf", sat=1.3),
    "earthy_forest": dict(wall="#c9d1ae", acc=["#4f6b3a", "#8a6a43", "#c9a23f"], rug="#6b5a3a", curtain="#a7b98a",
                          wash=[1.05, 1.0], surf=None, carpet="#7d8a5a", sat=0.9),
    "bold_contrast": dict(wall="#fafafa", acc=["#121212", "#d62828", "#f4f4f4"], rug="#121212", curtain="#d62828",
                          wash=[0.2, 0.5], surf=("wash", 0.04, 1.9), carpet="#2a2a2a", sat=1.3),
    "bold_gallery": dict(wall="#8c1c22", acc=["#111111", "#f2b705", "#1f4fa0"], rug="#111111", curtain="#111111",
                         wash=[0.3, 0.4], surf=("paint", 1.0, 0.6), carpet="#2a2a2a", sat=1.3),
    "vibrant": dict(wall="#f5f0e8", acc=["#ff6b35", "#19b5a5", "#e71d73"], rug="#19b5a5", curtain="#ffd23f",
                    wash=[0.9, 1.05], surf=None, carpet="#19b5a5", sat=1.4),
    "muted_pastel": dict(wall="#e9dcd8", acc=["#a9b8a0", "#c99fa5", "#a3b8cc"], rug="#c9aaa8", curtain="#e3e6dc",
                         wash=[0.6, 1.12], surf=("paint", 0.3, 1.7), carpet="#d6c8c4", sat=0.75),
}

LIGHT = {
    "warm_ambient": dict(cct=2700, W=120, win=110, lamps=True, fx=["table_lamps", "floor_lamp"]),
    "task": dict(cct=4300, W=200, win=160, lamps=True, fx=["desk_lamp", "reading_lamps"]),
    "statement": dict(cct=3000, W=150, win=140, lamps=True, fx=["chandelier"]),
    "pendants": dict(cct=3000, W=150, win=150, lamps=True, fx=["pendant_row"]),
    "recessed": dict(cct=3600, W=260, win=150, lamps=False, fx=["downlights", "cove"]),
    "hidden_soft": dict(cct=2900, W=140, win=110, lamps=False, fx=["cove"]),
    "natural": dict(cct=5200, W=80, win=400, lamps=False, fx=[], sheer=True),
    "cool_arch": dict(cct=5800, W=330, win=150, lamps=False, fx=["downlights"]),
    "edison": dict(cct=2400, W=90, win=90, lamps=True, fx=["edison_pendants"]),
    "sconces": dict(cct=2800, W=100, win=110, lamps=True, fx=["sconces"]),
    "mirror_task": dict(cct=4000, W=90, win=120, lamps=True, fx=["mirror_sconces"]),
    "accent": dict(cct=3000, W=80, win=60, lamps=True, fx=["shelf_lights", "sconces"]),
    "cool_focused": dict(cct=6000, W=110, win=70, lamps=True, fx=["picture_lights"]),
    "daylight_sim": dict(cct=5200, W=300, win=400, lamps=False, fx=["downlights"], sheer=True),
}

MOOD = {
    "serene": dict(cct=4000, scale=0.95, sat=0.65, val=1.0, add={"plant": 1, "candle": 1}),
    "cozy": dict(cct=2500, scale=0.6, sat=1.0, val=0.85, lamps=True, add={"cushion": 2, "candle": 2}),
    "energetic": dict(cct=5200, scale=1.3, sat=1.45, val=1.0, add={"flowers": 1, "tabletop_decor": 2}),
    "luxurious": dict(cct=2900, scale=0.85, sat=1.15, val=0.8, metal="brass", wood="dark", add={"vase": 2}),
    "clinical": dict(cct=6500, scale=1.35, sat=0.35, val=1.05, add={}),
    "rustic": dict(cct=3300, scale=1.0, sat=0.8, val=0.95, wood="mid", win=1.4, add={"basket": 2, "plant": 1}),
    "dark_moody": dict(cct=2700, scale=0.45, sat=0.9, val=0.42, lamps=True, add={"candle": 2}),
    "adventurous": dict(cct=6300, scale=0.45, sat=1.3, val=0.7, lamps=True, add={"globe": 1}),
    "social": dict(cct=3000, scale=1.2, sat=1.1, val=1.0, lamps=True, add={"flowers": 1, "tableware": 2}),
    "dramatic": dict(cct=3200, scale=0.4, sat=1.0, val=0.45, lamps=True, add={}),
    "formal": dict(cct=3000, scale=0.85, sat=1.1, val=0.78, metal="brass", wood="dark", add={"books": 2}),
}


def st(wood, metal, decor=None, rug=False, **kw):
    return dict(wood=wood, metal=metal, decor=decor or {}, rug=rug, **kw)


def fl(fam, q, rug=False, **kw):
    return dict(fam=fam, q=q, rug=rug, **kw)


SPEC: dict = {}


SPEC["bathroom"] = {
    "design_style": ("style", {
        "Modern Minimalist": st("light", "chrome", {"vase": 1}),
        "Industrial Loft": st("dark", "black", {"basket": 1, "candle": 1}),
        "Scandinavian": st("light", "chrome", {"plant": 1, "basket": 1}),
        "Traditional Classic": st("dark", "brass", {"vase": 1, "candle": 1}),
        "Coastal Retreat": st("light", "chrome", {"basket": 1, "plant": 1}),
        "Japandi": st("mid", "black", {"vase": 1, "plant": 1})}),
    "primary_color_palette": ("palette", {
        "Monochrome White & Gray": "monochrome", "Warm Earth Tones": "warm_earth", "Cool Ocean Blues": "ocean",
        "Moody Dark Hues": "moody_dark", "Soft Pastel Accents": "pastel_accent", "Jewel Tones & Gold": "jewel_gold"}),
    "wall_and_floor_material": ("bath_surface", {
        "Large Format Porcelain": dict(walls=fl(["Porcelain", "Tiles"], "large plain white or light porcelain wall tiles with thin joints"),
                                       floor=fl(["Porcelain", "Tiles"], "large format porcelain floor tiles")),
        "Natural Stone & Marble": dict(walls=fl(["Marble", "Travertine"], "veined white or beige marble wall"),
                                       floor=fl(["Marble", "Travertine"], "veined marble floor")),
        "Subway Tile & Herringbone": dict(walls=fl(["Tiles"], "glossy white rectangular subway tiles"),
                                          floor=dict(proc="herringbone")),
        "Textured Concrete": dict(walls=fl(["Concrete"], "rough grey textured concrete wall"),
                                  floor=fl(["Concrete"], "matte grey concrete floor")),
        "Wood-look Planks": dict(walls=None, accent=fl(["Wood", "Planks", "WoodFloor"], "long wood-grain planks on a wall"),
                                 floor=fl(["WoodFloor"], "long straight wood plank floor"))}),
    "vanity_layout": ("vanity", {
        "Floating Double Sink": dict(kind="floating", w=1.5, basins=2),
        "Freestanding Single Basin": dict(kind="washstand", w=0.8, basins=1),
        "Corner Compact Unit": dict(kind="corner", w=0.55, basins=1),
        "Wall-Mounted Console": dict(kind="console", w=1.0, basins=1),
        "Custom Built-In Cabinet": dict(kind="builtin", w=None, basins=1),
        "Pedestal Sink": dict(kind="pedestal", w=0.55, basins=1)}),
    "shower_configuration": ("shower", {
        "Frameless Glass Walk-in": dict(kind="walkin"), "Black-Framed Glass Enclosure": dict(kind="framed"),
        "Tub-Shower Combo with Curtain": dict(kind="tub"), "Open Concept with Bench": dict(kind="open_bench")}),
    "lighting_scheme": ("light", {
        "Recessed Ambient": dict(key="recessed", fx=["downlights"]),
        "Statement Pendant & Sconces": dict(key="statement", fx=["pendant_single", "mirror_sconces"]),
        "Natural Daylight Focus": dict(key="natural"),
        "Soft Indirect Glow": dict(key="hidden_soft", W=100, cct=2700),
        "Vintage Edison Bulbs": dict(key="edison", fx=["edison_pendants"]),
        "Mirror-Flanking Task Lights": dict(key="mirror_task")}),
    "decoration_and_accessories": ("decor", {
        "Potted Plants & Natural Elements": dict(n=6, art=0, cats={"plant": 4, "basket": 1, "tabletop_decor": 1}),
        "Art Gallery Wall": dict(n=1, art=4, gallery=True, cats={"vase": 1}),
        "Woven Textiles & Rugs": dict(n=3, art=0, cats={"basket": 3}, rug=True),
        "Minimalist Ceramic Vessels": dict(n=3, art=0, cats={"vase": 3}),
        "No Clutter / Bare": dict(n=0, art=0, cats={}, bare=True)}),
    "mood_and_atmosphere": ("mood", {
        "Spa-Like Serenity": "serene", "Energizing & Bright": "energetic", "Cozy & Intimate": "cozy",
        "Luxurious Opulence": "luxurious", "Rustic & Organic": "rustic", "Crisp & Clinical": "clinical"}),
    "storage_solution": ("bath_storage", {
        "Hidden Cabinet Drawers": dict(kind="tall_cabinet"), "Open Shelving Units": dict(kind="open_shelves"),
        "Recessed Wall Niches": dict(kind="niches"), "Over-Toilet Cabinet": dict(kind="over_toilet"),
        "Integrated Vanity Drawers Only": dict(kind="none")}),
    "mirror_type": ("mirror", {
        "Oversized Full Wall": dict(kind="full"), "Antique Ornate Frame": dict(kind="ornate"),
        "Tri-Fold Medicine Cabinet": dict(kind="trifold"), "Asymmetrical Cluster": dict(kind="cluster")}),
}


SPEC["bedroom"] = {
    "design_style": ("style", {
        "Minimalist": st("light", "chrome", {"vase": 1}),
        "Scandinavian": st("light", "black", {"plant": 2, "vase": 1, "basket": 1}, rug=True),
        "Industrial": st("dark", "black", {"books": 1, "tabletop_decor": 1}),
        "Bohemian": st("mid", "brass", {"plant": 3, "basket": 2, "cushion": 2}, rug=True, boho=True),
        "Mid-Century Modern": st("mid", "brass", {"vase": 1, "tabletop_decor": 1, "plant": 1}, rug=True)}),
    "color_palette": ("palette", {"Cool Neutrals": "cool_neutral", "Warm Earth Tones": "warm_earth",
                                  "Pastel Soft": "pastel", "Monochrome": "monochrome", "Jewel Tones": "jewel"}),
    "bed_frame_material": ("bed", {
        "Solid Wood": dict(frame="wood"), "Upholstered Fabric": dict(frame="fabric"), "Metal Frame": dict(frame="metal")}),
    "flooring_type": ("floor", {
        "Hardwood": fl(["WoodFloor"], "straight-laid solid hardwood floorboards"),
        "Plush Carpet": fl(["Carpet"], "soft plush wall-to-wall carpet"),
        "Polished Concrete": fl(["Concrete"], "smooth polished grey concrete floor"),
        "Herringbone Parquet": fl(["WoodFloor"], "wooden parquet blocks in a herringbone pattern", tag="herringbone")}),
    "lighting_approach": ("light", {
        "Warm Ambient": dict(key="warm_ambient"), "Task-Focused": dict(key="task"),
        "Statement Fixture": dict(key="statement"), "Recessed & Hidden": dict(key="recessed")}),
    "storage_solution": ("storage", {
        "Built-in Wardrobes": dict(kind="builtin"), "Freestanding Dresser": dict(kind="dresser"),
        "Open Shelving": dict(kind="open_shelves"), "Under-bed Focus": dict(kind="underbed")}),
    "wall_treatment": ("wall", {
        "Solid Paint": dict(),
        "Accent Wallpaper": dict(accent=dict(pat="damask")),
        "Wood Paneling": dict(walls=fl(["Wood", "Planks", "PaintedWood"], "vertical wooden wall boards or panels")),
        "Exposed Brick": dict(walls=fl(["Bricks"], "bare red brick wall"))}),
    "furniture_layout": ("layout", {
        "Symmetrical Center": dict(p="sym"), "Asymmetrical Corner": dict(p="corner"),
        "Raised Platform": dict(p="platform"), "Window-Facing": dict(p="window")}),
    "decor_density": ("decor", {
        "Sparse": dict(n=1, art=0, cats={"vase": 1}),
        "Moderate": dict(n=5, art=2, cats={"plant": 2, "vase": 1, "books": 1, "candle": 1}),
        "Curated Gallery": dict(n=4, art=7, gallery=True, cats={"vase": 1, "sculpture": 1, "books": 1}),
        "Eclectic Maximalist": dict(n=16, art=6, gallery=True, rug=True, textiles=True,
                                    cats={"plant": 4, "cushion": 3, "books": 2, "vase": 2, "candle": 2,
                                          "tabletop_decor": 2, "basket": 1})}),
    "target_mood": ("mood", {"Serene & Calm": "serene", "Cozy & Intimate": "cozy",
                             "Vibrant & Energetic": "energetic", "Luxurious & Refined": "luxurious"}),
}


SPEC["children_room"] = {
    "theme_style": ("style", {
        "Scandinavian Minimalist": st("light", "chrome", {"toy": 2, "basket": 1, "plant": 1}),
        "Playful Cartoon": st("light", "chrome", {"toy": 6, "cushion": 1}, wall_pat="dots", round=True),
        "Nature Explorer": st("mid", "black", {"toy": 3, "plant": 3, "globe": 1}, wall_pat="mural", tent=True),
        "Modern Geometric": st("light", "black", {"toy": 3, "tabletop_decor": 1}, wall_pat="geo"),
        "Vintage Storybook": st("mid", "brass", {"books": 3, "toy": 2}, rocking_horse=True, wall_pat="floral")}),
    "dominant_color_palette": ("palette", {"Pastel Soft Tones": "pastel", "Bold Primary": "bold_primary",
                                           "Monochrome Neutrals": "monochrome", "Earthy Forest": "earthy_forest"}),
    "primary_material": ("material", {
        "Light Wood & Cotton": dict(wood="light", uph="cotton"),
        "Plastic & Metal Accents": dict(wood="light", metal="chrome", uph="plastic", plastic=True),
        "Natural Rattan & Linen": dict(wood="mid", uph="linen", wicker=True)}),
    "furniture_layout": ("layout", {
        "Open Floor Focus": dict(p="open"), "Zoned Activity Areas": dict(p="zoned"),
        "Symmetrical Centerpiece": dict(p="sym"), "Wall-Hugging Maximized": dict(p="wallhug")}),
    "lighting_style": ("light", {
        "Soft Ambient Glow": dict(key="warm_ambient", W=90),
        "Task-Oriented & Adjustable": dict(key="task"),
        "Statement Ceiling Fixture": dict(key="statement", playful=True),
        "Natural Light Maximized": dict(key="natural")}),
    "storage_solution": ("kid_storage", {
        "Open Shelves & Baskets": dict(kind="open"), "Closed Cabinets & Built-ins": dict(kind="closed"),
        "Modular Cubby Systems": dict(kind="cubby"), "Under-Bed Drawers": dict(kind="underbed")}),
    "decor_focus": ("decor", {
        "Framed Wall Art": dict(n=2, art=5, gallery=True, cats={"toy": 1, "vase": 1}),
        "Soft Toys & Textiles": dict(n=8, art=0, textiles=True, rug=True, cats={"toy": 6, "cushion": 3}),
        "Educational Props": dict(n=4, art=0, board=True, cats={"globe": 1, "books": 3}),
        "Minimalist & Clutter-Free": dict(n=0, art=0, cats={}, bare=True)}),
    "mood_atmosphere": ("mood", {"Calm & Restful": "serene", "Energetic & Creative": "energetic",
                                 "Cozy & Nurturing": "cozy", "Adventurous & Imaginative": "adventurous"}),
    "flooring_type": ("floor", {
        "Hardwood with Area Rugs": fl(["WoodFloor"], "light hardwood floorboards", rug=True),
        "Wall-to-Wall Carpet": fl(["Carpet"], "soft wall-to-wall carpet"),
        "Cork Flooring": fl(["Cork"], "speckled brown cork floor"),
        "Interlocking Foam Mats": dict(fam=["WoodFloor"], q="light hardwood floorboards", proc="foam")}),
    "activity_zone": ("activity", {
        "Art & Craft Corner": dict(kind="art"), "Reading Nook": dict(kind="reading"),
        "Music Corner": dict(kind="music"), "Study Desk Station": dict(kind="study")}),
}


SPEC["gallery"] = {
    "art_display_style": ("art_style", {
        "minimalist_white_cube": dict(wood="light", metal="chrome", n_art=4, frame="thin", hang="spaced", white=True),
        "eclectic_salon_hang": dict(wood="mid", metal="brass", n_art=26, frame="mixed", hang="salon"),
        "industrial_raw": dict(wood="dark", metal="black", n_art=7, frame="canvas", hang="row", rails=True),
        "classic_gilded": dict(wood="dark", metal="brass", n_art=7, frame="gilded", hang="sym", lights=True)}),
    "primary_color_palette": ("palette", {"monochrome_neutral": "monochrome", "earth_tones": "warm_earth",
                                          "bold_contrasting": "bold_gallery", "pastel_soft": "pastel"}),
    "wall_material": ("wall", {
        "smooth_plaster": dict(),
        "exposed_brick": dict(walls=fl(["Bricks"], "bare brick wall")),
        "textured_wood_panel": dict(walls=fl(["Wood", "Planks"], "wooden wall panels with visible grain"))}),
    "flooring_type": ("floor", {
        "polished_concrete": fl(["Concrete"], "smooth polished grey concrete floor"),
        "hardwood_parquet": fl(["WoodFloor"], "wooden parquet floor in a herringbone pattern", tag="herringbone"),
        "large_format_tile": fl(["Tiles", "Porcelain"], "large format plain floor tiles"),
        "polished_terrazzo": fl(["Terrazzo"], "polished terrazzo floor with stone chips")}),
    "furniture_arrangement": ("layout", {
        "open_central_flow": dict(p="open"), "perimeter_focused": dict(p="perimeter"), "zoned_clusters": dict(p="zoned")}),
    "lighting_temperature": ("light", {
        "cool_focused": dict(key="cool_focused"), "warm_ambient": dict(key="warm_ambient", W=220, fx=["floor_lamp"]),
        "natural_daylight_sim": dict(key="daylight_sim")}),
    "decorative_elements": ("decor", {
        "botanical_living": dict(n=8, art=0, cats={"plant": 8}),
        "abstract_sculptural": dict(n=4, art=0, cats={"sculpture": 4}, floor_sculpt=2),
        "vintage_artifacts": dict(n=5, art=0, cats={"vase": 2, "wall_clock": 1, "globe": 1, "chest_trunk": 1}),
        "digital_media_screens": dict(n=0, art=0, cats={}, screens=3)}),
    "spatial_mood": ("mood", {"contemplative_serene": "serene", "vibrant_social": "energetic",
                              "dramatic_theatrical": "dramatic"}),
    "display_fixtures": ("display", {
        "white_plinths": dict(kind="plinths", n=4), "glass_vitrines": dict(kind="vitrines", n=3),
        "freestanding_partitions": dict(kind="partitions", n=2)}),
    "seating_integration": ("gseat", {
        "none_standing_only": dict(kind="none"), "minimal_bench_seating": dict(kind="benches"),
        "lounge_conversation_pods": dict(kind="pods")}),
}


SPEC["kitchen"] = {
    "design_style": ("style", {
        "Modern Minimalist": st("light", "chrome", {"vase": 1}),
        "Rustic Farmhouse": st("mid", "black", {"basket": 2, "plant": 1, "cookware": 1}),
        "Industrial Loft": st("dark", "black", {"cookware": 1, "small_appliance": 1}),
        "Scandinavian": st("light", "black", {"plant": 1, "vase": 1}),
        "Traditional Classic": st("dark", "brass", {"vase": 1, "tableware": 1}),
        "Mid-Century Modern": st("mid", "brass", {"vase": 1, "tabletop_decor": 1})}),
    "color_palette": ("palette", {
        "Neutral Monochrome": "mono_soft", "Warm Earth Tones": "warm_earth", "Cool Blues & Grays": "cool_blue",
        "Soft Pastels": "pastel", "Bold High Contrast": "bold_contrast", "Jewel Tones": "jewel"}),
    "cabinet_finish": ("cabinet", {
        "Glossy Solid Color": dict(door="flat", finish="gloss", uppers="closed"),
        "Matte Wood Grain": dict(door="flat", finish="wood", uppers="closed"),
        "Open Shelving Only": dict(door="flat", finish="paint", uppers="open"),
        "Shaker Painted": dict(door="shaker", finish="paint", uppers="closed"),
        "Glass Front": dict(door="shaker", finish="paint", uppers="glass"),
        "Two-Tone Combination": dict(door="flat", finish="twotone", uppers="closed")}),
    "countertop_material": ("counter", {
        "Engineered Quartz": fl(["Marble", "Terrazzo", "Granite"], "uniform white or light grey engineered quartz with fine even speckle"),
        "Butcher Block Wood": fl(["Wood", "WoodFloor"], "thick wooden butcher block made of glued strips"),
        "Polished Concrete": fl(["Concrete"], "smooth grey polished concrete"),
        "Natural Marble": fl(["Marble"], "white marble with visible grey veins"),
        "Classic Granite": fl(["Granite"], "speckled granite with mineral flecks"),
        "Stainless Steel": dict(steel=True)}),
    "spatial_layout": ("layout", {
        "Island Centered": dict(p="island"), "L-Shape Corner": dict(p="L"), "Peninsula Divider": dict(p="peninsula"),
        "U-Shape Wrap": dict(p="U"), "Galley Corridor": dict(p="galley"), "Straight Single-Wall": dict(p="single")}),
    "lighting_scheme": ("light", {
        "Integrated Recessed": dict(key="recessed"), "Statement Pendants": dict(key="pendants"),
        "Warm Wall Sconces": dict(key="sconces"), "Large Window Focus": dict(key="natural"),
        "Chandelier Centerpiece": dict(key="statement")}),
    "backsplash_type": ("backsplash", {
        "Full Slab Extension": dict(same=True),
        "Exposed Brick": fl(["Bricks"], "bare red brick"),
        "Textured Stone": fl(["Travertine", "Granite", "Bricks"], "rough natural split stone wall"),
        "Classic Subway": fl(["Tiles"], "glossy white rectangular subway tiles"),
        "Geometric Mosaic": dict(pat="hexmosaic"),
        "Large Format Porcelain": fl(["Porcelain", "Tiles"], "large plain porcelain panels")}),
    "dining_seating": ("dining", {
        "Bar Stools at Counter": dict(kind="stools"), "Small Dining Table": dict(kind="table"),
        "Built-in Banquette": dict(kind="banquette"), "No Seating": dict(kind="none")}),
    "decor_level": ("decor", {
        "Minimalist Clean": dict(n=0, art=0, cats={}, bare=True),
        "Functional Lived-In": dict(n=8, art=0, cats={"cookware": 3, "small_appliance": 2, "coffee_machine": 1, "tableware": 2}),
        "Curated Artistic": dict(n=4, art=2, cats={"vase": 3, "sculpture": 1}),
        "Botanical Fresh": dict(n=7, art=0, cats={"plant": 7}),
        "Eclectic Maximalist": dict(n=14, art=3, cats={"plant": 3, "tableware": 3, "vase": 2, "cookware": 2,
                                                       "tabletop_decor": 2, "small_appliance": 1, "books": 1})}),
    "primary_mood": ("mood", {"Professional Chef": "clinical", "Cozy & Intimate": "cozy",
                              "Bright & Energetic": "energetic", "Calm & Serene": "serene",
                              "Social & Entertaining": "social"}),
}


SPEC["library"] = {
    "design_style": ("style", {
        "modern_minimalist": st("light", "chrome", {"vase": 1}),
        "classic_traditional": st("dark", "brass", {"vase": 1, "candle": 1}, rug=True),
        "industrial_loft": st("dark", "black", {"tabletop_decor": 1}),
        "scandinavian_cozy": st("light", "black", {"plant": 1, "basket": 1, "cushion": 1}, rug=True),
        "art_deco_glamour": st("dark", "brass", {"sculpture": 1, "vase": 1}),
        "rustic_cottage": st("mid", "black", {"basket": 1, "plant": 1}, rug=True)}),
    "primary_color_palette": ("palette", {
        "warm_neutrals": "neutral", "cool_blues_and_grays": "cool_blue", "rich_jewel_tones": "jewel",
        "monochromatic_black_and_white": "black_white", "earth_tones_and_wood": "warm_earth",
        "pastel_and_soft_hues": "pastel"}),
    "wall_material_finish": ("wall", {
        "smooth_painted_drywall": dict(),
        "textured_wallpaper": dict(walls_pat="damask"),
        "exposed_brick": dict(walls=fl(["Bricks"], "bare brick wall")),
        "wood_paneling": dict(walls=fl(["Wood", "Planks", "PaintedWood"], "wooden wall panels")),
        "acoustic_fabric_panels": dict(panels="fabric")}),
    "shelving_configuration": ("shelving", {
        "floor_to_ceiling_built_ins": dict(kind="builtin"), "modular_freestanding_units": dict(kind="modular"),
        "floating_wall_shelves": dict(kind="floating"), "central_island_stacks": dict(kind="island"),
        "ladder_accessible_high_tiers": dict(kind="ladder")}),
    "seating_arrangement": ("layout", {
        "centralized_reading_cluster": dict(p="cluster"), "perimeter_window_nooks": dict(p="window"),
        "individual_study_carrels": dict(p="carrels"), "open_lounge_zones": dict(p="lounge")}),
    "lighting_scheme": ("light", {
        "abundant_natural_light": dict(key="natural"), "warm_ambient": dict(key="warm_ambient"),
        "focused_task_lighting": dict(key="task"), "dramatic_accent_lighting": dict(key="accent"),
        "indirect_hidden_lighting": dict(key="hidden_soft")}),
    "decorative_theme": ("decor", {
        "botanical_and_greenery": dict(n=9, art=0, cats={"plant": 9}),
        "minimalist_and_uncluttered": dict(n=0, art=0, cats={}, bare=True),
        "vintage_and_antique": dict(n=5, art=1, cats={"globe": 1, "wall_clock": 1, "chest_trunk": 1, "vase": 1,
                                                       "grandfather_clock": 1}),
        "geometric_and_abstract": dict(n=3, art=3, abstract=True, cats={"sculpture": 3}),
        "cultural_and_artifacts": dict(n=6, art=0, cats={"sculpture": 4, "vase": 2}, pedestals=2)}),
    "flooring_type": ("floor", {
        "polished_hardwood": fl(["WoodFloor"], "polished straight hardwood floorboards"),
        "plush_area_rugs": fl(["WoodFloor"], "hardwood floorboards", rug=True, rugs=2),
        "polished_concrete": fl(["Concrete"], "smooth polished grey concrete floor"),
        "natural_stone_tile": fl(["Marble", "Travertine", "Tiles"], "natural stone floor tiles"),
        "woven_cork": fl(["Cork"], "speckled brown cork floor")}),
    "ambient_mood": ("mood", {"serene_and_contemplative": "serene", "energetic_and_inspiring": "energetic",
                              "intimate_and_cozy": "cozy", "formal_and_academic": "formal"}),
    "workspace_integration": ("workspace", {
        "dedicated_desk_area": dict(kind="desk"), "shared_collaboration_table": dict(kind="table"),
        "no_workspace_focus": dict(kind="none")}),
}


SPEC["living_room"] = {
    "style": ("style", {
        "Scandinavian": st("light", "black", {"plant": 2, "vase": 1, "basket": 1}, rug=True),
        "Industrial": st("dark", "black", {"books": 1, "tabletop_decor": 1}),
        "Mid-Century Modern": st("mid", "brass", {"vase": 1, "plant": 1, "tabletop_decor": 1}, rug=True),
        "Bohemian": st("mid", "brass", {"plant": 3, "basket": 2, "cushion": 3}, rug=True, boho=True),
        "Traditional": st("dark", "brass", {"vase": 2, "candle": 1}, rug=True),
        "Japandi": st("mid", "black", {"vase": 1, "plant": 1})}),
    "color_palette": ("palette", {
        "Neutrals": "neutral", "Cool Blues & Greys": "cool_blue", "Warm Earth Tones": "warm_earth",
        "Jewel Tones": "jewel", "Monochrome": "monochrome", "Muted Pastels": "muted_pastel"}),
    "dominant_materials": ("material", {
        "Light Wood & Linen": dict(wood="light", uph="linen"),
        "Metal & Glass": dict(metal="chrome", uph="linen", glass=True),
        "Dark Walnut & Leather": dict(wood="dark", uph="leather"),
        "Rattan & Woven Textiles": dict(wood="mid", uph="linen", wicker=True),
        "Velvet & Brass": dict(metal="brass", uph="velvet"),
        "Stone & Plaster": dict(wood="light", uph="linen", stone=True, plaster=True)}),
    "layout_type": ("layout", {
        "Open Conversation": dict(p="conversation"), "TV-Centric Focal": dict(p="tv"),
        "Symmetrical Formal": dict(p="sym"), "Asymmetrical Cozy": dict(p="corner"),
        "Modular Lounge": dict(p="island"), "Multi-Functional Hybrid": dict(p="hybrid")}),
    "lighting_scheme": ("light", {
        "Natural Light Maximizing": dict(key="natural"), "Statement Pendants": dict(key="pendants", big=True),
        "Warm Layered Lamps": dict(key="warm_ambient", fx=["table_lamps", "floor_lamp", "floor_lamp"]),
        "Soft Ambient Hidden": dict(key="hidden_soft"), "Cool Architectural Overhead": dict(key="cool_arch")}),
    "decor_density": ("decor", {
        "Minimalist Bare": dict(n=0, art=0, cats={}, bare=True),
        "Curated Essentialist": dict(n=1, art=1, cats={"vase": 1}),
        "Gallery Art Focused": dict(n=2, art=8, gallery=True, cats={"vase": 1, "books": 1}),
        "Botanical Heavy": dict(n=10, art=0, cats={"plant": 10}),
        "Textured Maximalist": dict(n=10, art=2, rug=True, textiles=True, cats={"cushion": 5, "basket": 2, "vase": 2,
                                                                            "candle": 1}),
        "Nostalgic Collector": dict(n=8, art=2, shelf=True, cats={"books": 3, "wall_clock": 1, "globe": 1, "vase": 2,
                                                                  "tabletop_decor": 2})}),
    "flooring": ("floor", {
        "Wide Plank Hardwood": fl(["WoodFloor", "Planks"], "wide natural oak floor planks"),
        "Exposed Polished Concrete": fl(["Concrete"], "smooth polished grey concrete floor"),
        "Patterned Vintage Rug": fl(["WoodFloor"], "dark hardwood floorboards", rug=True, rug_q="large vintage rug with a patterned field and a contrasting border"),
        "Natural Seagrass": fl(["Wicker", "Carpet"], "natural woven seagrass or sisal floor covering in tan", proc="weave"),
        "Large Format Tile": fl(["Tiles", "Porcelain"], "large format plain floor tiles"),
        "Herringbone Parquet": fl(["WoodFloor"], "wooden parquet blocks in a herringbone pattern", tag="herringbone")}),
    "mood_vibe": ("mood", {"Serene & Zen": "serene", "Energetic & Social": "energetic", "Relaxed & Rustic": "rustic",
                           "Sophisticated & Elegant": "luxurious", "Dark & Moody": "dark_moody"}),
    "seating_config": ("seating", {
        "Large U-Sectional": dict(kind="u_sectional"), "Sofa & Accent Chairs": dict(kind="sofa_chairs"),
        "Classic 3-Piece Set": dict(kind="three_piece"), "Low Floor Cushions": dict(kind="floor_cushions"),
        "Paired Loveseats": dict(kind="loveseats"), "Bench & Ottoman Cluster": dict(kind="bench_ottoman")}),
    "window_treatment": ("window", {
        "Sheer Curtains": dict(kind="sheer"), "Industrial Blinds": dict(kind="blinds"),
        "Bamboo Roman Shades": dict(kind="roman"), "Layered Linen Panels": dict(kind="layered"),
        "Heavy Velvet Drapes": dict(kind="velvet"), "Wooden Shutters": dict(kind="shutters")}),
}


SPEC["waiting_room"] = {
    "design_style": ("style", {
        "modern": st("light", "chrome", {"vase": 1}),
        "traditional": st("dark", "brass", {"vase": 1, "candle": 1}, rug=True),
        "industrial": st("dark", "black", {"tabletop_decor": 1}),
        "scandinavian": st("light", "black", {"plant": 1, "basket": 1}),
        "biophilic": st("mid", "black", {"plant": 4}),
        "art_deco": st("dark", "brass", {"sculpture": 1, "vase": 1})}),
    "primary_color_palette": ("palette", {
        "neutral_tones": "neutral", "cool_blues_grays": "cool_blue", "warm_earths": "warm_earth",
        "monochrome_black_white": "black_white", "vibrant_accents": "vibrant", "pastel_muted": "muted_pastel"}),
    "seating_layout": ("layout", {
        "circular_arrangement": dict(p="circle"), "linear_wall_seating": dict(p="linear"),
        "clustered_pods": dict(p="pods"), "individual_isolated_chairs": dict(p="isolated"),
        "bench_style_row": dict(p="benches"), "l_shaped_conversation": dict(p="L")}),
    "material_focus": ("material", {
        "polished_wood_glass": dict(wood="mid", uph="linen", glass=True),
        "exposed_concrete_metal": dict(metal="black", uph="leather", concrete=True),
        "soft_textiles_carpet": dict(uph="velvet", rug=True),
        "natural_stone_timber": dict(wood="mid", uph="linen", stone=True),
        "high_gloss_laminate": dict(uph="plastic", gloss=True),
        "woven_rattan_fabric": dict(wood="mid", uph="linen", wicker=True)}),
    "lighting_type": ("light", {
        "warm_ambient_recessed": dict(key="recessed", cct=2800, fx=["downlights", "cove"]),
        "natural_daylight": dict(key="natural"), "statement_pendant_fixtures": dict(key="pendants", big=True),
        "wall_sconce_lighting": dict(key="sconces"), "vintage_edison_bulbs": dict(key="edison")}),
    "wall_decoration": ("walldeco", {
        "minimalist_art": dict(n_art=2, kind="large"), "nature_photography": dict(n_art=5, kind="photo"),
        "abstract_geometric": dict(n_art=4, kind="geo"), "living_green_wall": dict(n_art=0, kind="green"),
        "framed_gallery_cluster": dict(n_art=12, kind="cluster")}),
    "flooring_type": ("floor", {
        "luxury_vinyl_plank": fl(["WoodFloor"], "light even-toned vinyl plank floor with a wood look"),
        "commercial_carpet_tile": fl(["Carpet"], "grey commercial carpet tiles", grid=True, proc="carpet_tile"),
        "polished_concrete": fl(["Concrete"], "smooth polished grey concrete floor"),
        "terrazzo": fl(["Terrazzo"], "polished terrazzo floor with stone chips"),
        "ceramic_large_format": fl(["Tiles", "Porcelain"], "large format ceramic floor tiles"),
        "herringbone_hardwood": fl(["WoodFloor"], "hardwood in a herringbone pattern", tag="herringbone")}),
    "accessory_theme": ("decor", {
        "reading_magazines_plants": dict(n=6, art=0, cats={"plant": 4, "books": 2}, racks=2),
        "statement_sculpture": dict(n=1, art=0, cats={}, big_sculpture=True),
        "modular_side_tables": dict(n=3, art=0, cats={"vase": 2, "books": 1}, side_tables=4),
        "interactive_digital_display": dict(n=1, art=0, cats={"plant": 1}, screens=1),
        "artisan_pottery_books": dict(n=8, art=0, cats={"vase": 5, "books": 3}, shelf=True)}),
    "acoustic_treatment": ("acoustic", {
        "fabric_acoustic_panels": dict(kind="fabric"), "wood_slats_diffusers": dict(kind="slats"),
        "open_minimal": dict(kind="none"), "cork_textured_walls": dict(kind="cork")}),
    "overall_mood": ("mood", {"calm_sanctuary": "serene", "professional_efficient": "clinical",
                              "energetic_creative": "energetic", "luxurious_refined": "luxurious",
                              "welcoming_community": "social"}),
}


ASSET_Q = {
    ("bedroom", "bed_frame_material", "Solid Wood"): [("bed", "bed", "double bed with a visible solid wooden frame and a wooden headboard")],
    ("bedroom", "bed_frame_material", "Upholstered Fabric"): [("bed", "bed", "double bed with a padded fabric-upholstered headboard and fabric-covered frame")],
    ("bedroom", "bed_frame_material", "Metal Frame"): [("bed", "bed", "double bed with a slim black or brass metal frame and a metal rail headboard")],
    ("living_room", "seating_config", "Large U-Sectional"): [("sofa", "sofa", "large sectional corner sofa (L or U shaped modular sofa)")],
    ("living_room", "seating_config", "Sofa & Accent Chairs"): [("sofa", "sofa", "three-seat sofa"), ("chair", "armchair", "upholstered accent armchair")],
    ("living_room", "seating_config", "Classic 3-Piece Set"): [("sofa", "sofa", "classic three-seat sofa with rolled arms"), ("chair", "armchair", "classic upholstered club armchair")],
    ("living_room", "seating_config", "Low Floor Cushions"): [("pouf", "ottoman", "round floor pouf or large floor cushion")],
    ("living_room", "seating_config", "Paired Loveseats"): [("sofa", "sofa", "two-seat loveseat sofa")],
    ("living_room", "seating_config", "Bench & Ottoman Cluster"): [("bench", "bench", "upholstered or wooden backless bench"), ("pouf", "ottoman", "upholstered ottoman")],
    ("children_room", "activity_zone", "Music Corner"): [("piano", "piano", "small upright piano or keyboard")],
    ("children_room", "activity_zone", "Art & Craft Corner"): [("easel", "easel", "painting easel")],
    ("children_room", "activity_zone", "Reading Nook"): [("seat", "armchair", "small cosy armchair or bean bag for a child")],
    ("children_room", "activity_zone", "Study Desk Station"): [("desk", "desk", "simple child's study desk")],
    ("library", "shelving_configuration", "ladder_accessible_high_tiers"): [("ladder", "ladder", "wooden library ladder")],
    ("gallery", "seating_integration", "minimal_bench_seating"): [("bench", "bench", "simple backless gallery bench")],
    ("gallery", "seating_integration", "lounge_conversation_pods"): [("sofa", "sofa", "modern lounge sofa"), ("chair", "armchair", "modern lounge armchair")],
    ("waiting_room", "seating_layout", "bench_style_row"): [("bench", "bench", "long backless waiting-room bench")],
    ("waiting_room", "seating_layout", "l_shaped_conversation"): [("sofa", "sofa", "modern three-seat sofa")],
    ("kitchen", "dining_seating", "Bar Stools at Counter"): [("stool", "stool", "tall bar stool for a kitchen counter")],
    ("kitchen", "dining_seating", "Small Dining Table"): [("table", "dining_table", "small dining table for two to four people"), ("chair", "chair", "dining chair")],
}

FIXTURE_Q = {
    "chandelier": ("ceiling_lamp", "large decorative chandelier with several arms or tiers"),
    "pendant_big": ("ceiling_lamp", "large decorative statement pendant lamp"),
    "pendant": ("ceiling_lamp", "single pendant lamp with a shade hanging from a cord"),
    "playful": ("ceiling_lamp", "playful colourful ceiling lamp for a child's room"),
    "sconce": ("wall_lamp", "wall sconce lamp"),
    "floor_lamp": ("floor_lamp", "floor lamp with a shade"),
    "table_lamp": ("table_lamp", "table lamp with a fabric shade"),
    "desk_lamp": ("table_lamp", "adjustable task desk lamp with an arm"),
}
