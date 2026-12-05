from __future__ import annotations


FIXED = {
    "art": [["#1f3b5a", "#d9a441", "#efe8dc", "#b5482f"], ["#2e5e4e", "#e6d5b8", "#8c3b2e", "#f2efe9"],
            ["#3d3d3d", "#c9b79c", "#f0ede6", "#7a8c9e"], ["#a63a2b", "#f0d9a8", "#2b4c6f", "#ece6dc"]],
    "decor": ["#efe9df", "#b9a07a", "#4a5a6a"],
    "curtain_default": "#f2efe9",
}

WALL = {"Warm White": "#f0ebe1", "Dusty Blue": "#8ea6bf", "Terracotta": "#b65e30", "Deep Green": "#1f5a3a",
        "Charcoal": "#343434", "Blush Pink": "#ebc6c2"}


UPH = {
    "Cognac Leather": dict(col="#8e5129", pillow="#b0733f", kind="leather", pref={"leather": 3.0}),
    "Emerald Velvet": dict(col="#1e5a45", pillow="#2b7358", kind="velvet", pref={"fabric": 1.0}),
    "Oatmeal Linen": dict(col="#d6cab2", pillow="#e4dac6", kind="linen", pref={"fabric": 1.0}),
    "Slate Grey": dict(col="#5d646d", pillow="#7a828b", kind="cotton", pref={"fabric": 1.0}),
    "Mustard Yellow": dict(col="#c8952a", pillow="#ddb04c", kind="cotton", pref={"fabric": 1.0}),
    "Navy Blue": dict(col="#22355c", pillow="#34507f", kind="cotton", pref={"fabric": 1.0}),
}


KIT = {
    "Scandinavian": dict(kit="scandi", wood="acg:Wood050", rough=0.5, metal="black",
                         styles={"scandinavian": 0.6, "japandi": 0.2, "modern_minimalist": 0.2},
                         materials={"wood": 0.7, "fabric": 0.3}),
    "Industrial": dict(kit="industrial", wood="acg:Planks037A", rough=0.75, metal="black",
                       styles={"industrial": 0.7, "rustic_farmhouse": 0.3}, materials={"metal": 0.6, "wood": 0.4}),
    "Mid-Century Modern": dict(kit="midcentury", wood="acg:Wood092", rough=0.35, metal="brass",
                               styles={"mid_century_modern": 1.0}, materials={"wood": 0.8, "fabric": 0.2}),
    "Traditional": dict(kit="traditional", wood="acg:Wood067", rough=0.15, metal="brass",
                        styles={"traditional_classic": 0.6, "victorian_antique": 0.4}, materials={"wood": 0.6, "fabric": 0.4}),
    "Rattan & Cane": dict(kit="rattan", wood="acg:Wood048", rough=0.5, metal="brass", cane="acg:Wicker013",
                          styles={"bohemian": 0.4, "coastal": 0.4, "rustic_farmhouse": 0.2}, materials={"wicker": 1.0}),
    "Contemporary": dict(kit="contemporary", wood="acg:Wood050", rough=0.1, metal="chrome",
                         styles={"contemporary": 0.5, "modern_minimalist": 0.5}, materials={"metal": 0.4, "glass": 0.3, "fabric": 0.3}),
}


KIT_LR = {k: dict(v) for k, v in KIT.items()}
KIT_LR["Scandinavian"].update(wood_mul="#ede5d5")

KIT_LR["Mid-Century Modern"].update(wood_mul="#78482a", splay=0.12)


KIT_LR["Industrial"].update(steel={"rgb": [0.02, 0.02, 0.022], "metal": 0.25, "rough": 0.5}, casters=True)


UPH_LR = {k: dict(v) for k, v in UPH.items()}
UPH_LR["Cognac Leather"].update(tex="acg:Leather037")
UPH_LR["Mustard Yellow"].update(col="#c39a00", pillow="#d8ae1c")


UPH_LR["Mustard Yellow"].update(col="#7a6c00", pillow="#94760f")


FEATURE = {
    "Plain Paint": None,
    "Exposed Brick": dict(material="acg:Bricks051", tile=1.0),
    "Wood Slats": dict(slats="acg:Wood048"),
    "Patterned Wallpaper": dict(pat={"kind": "diamond", "cols": ["#1d4a4f", "#d8b25a", "#f1e9d6"], "tile": [0.55, 0.55], "n": 3}),
    "Raw Concrete": dict(material="acg:Concrete031", tile=1.0, formwork=True),
}


NIGHT = [0.012, 0.016, 0.03]
LIGHT3 = {
    "Bright Daylight": dict(cct=5200, W=80, win=400, wcct=6000, lamps=False, fx=[], hdri_s=0.6, ev=0.0),
    "Warm Lamp Glow": dict(cct=2700, W=80, win=0, wcct=6500, lamps=True, fx=["table_lamps", "floor_lamp", "floor_lamp"],
                           hdri="fireplace", hdri_s=0.3, ev=0.5, lamp_s=1.6, lamp_cct=2000, backdrop=NIGHT),

    "Large Pendant": dict(cct=3000, W=100, win=0, wcct=6500, lamps=True, fx=["pendant_statement"], hdri="fireplace",
                              hdri_s=0.3, ev=0.5, backdrop=NIGHT),
    "Cool Bright Overhead": dict(cct=6500, W=400, win=0, wcct=6500, lamps=False, fx=["downlights"], hdri="photo_studio_01",
                                 hdri_s=0.3, ev=0.3, backdrop=NIGHT),
    "Hidden Cove Glow": dict(cct=2900, W=80, win=0, wcct=6500, lamps=False, fx=["cove_bright"], hdri="fireplace",
                             hdri_s=0.3, ev=0.5, backdrop=NIGHT),
}


LIGHT_LR = {k: dict(v) for k, v in LIGHT3.items()}
LIGHT_LR["Warm Lamp Glow"].update(wb_r=0.1)

WINDOW3 = {
    "Sheer Curtains": dict(kind="sheer"),
    "Linen Side Panels": dict(kind="linen_panels", col="#cdb894"),
    "Heavy Velvet Drapes": dict(kind="velvet", col="#6b1424"),
    "Venetian Blinds": dict(kind="blinds", metal="steel"),
    "Bamboo Roman Shades": dict(kind="roman"),
    "Wooden Shutters": dict(kind="shutters", col="#f3f1ec"),
}

DECOR3 = {
    "Bare Surfaces": dict(theme="bare", n=0, art=0, cats={}, bare=True),
    "Statement Pieces": dict(theme="statement", n=0, art=1, cats={}),
    "Gallery Wall": dict(theme="gallery", n=0, art=11, gallery=True, cats={}),
    "Indoor Jungle": dict(theme="jungle", n=4, art=0, cats={"plant": 4}),
    "Collector Shelves": dict(theme="collector", n=10, art=0, cats={"books": 3, "globe": 1, "vase": 2, "tabletop_decor": 3,
                                                                   "wall_clock": 1}),
}

LAYOUT3 = {"Conversation Circle": dict(p="conversation"), "TV-Facing": dict(p="tv"),
           "Wall-Lined": dict(p="wall"), "Lounge + Dining": dict(p="hybrid")}

SEATING3 = {"Large U-Sectional": dict(kind="u_sectional"), "Sofa & Accent Chairs": dict(kind="sofa_chairs"),
            "Classic 3-Piece Set": dict(kind="three_piece"), "Low Floor Cushions": dict(kind="floor_cushions"),
            "Paired Loveseats": dict(kind="loveseats"), "Bench & Ottoman Cluster": dict(kind="bench_ottoman")}

FLOOR3 = {"Wide Plank Hardwood": dict(), "Herringbone Parquet": dict(), "Polished Concrete": dict(),


          "Large Format Tile": dict(tiles=True), "Wall-to-Wall Carpet": dict(surface="acg:Carpet016"),
          "Large Patterned Rug": dict(big_rug=True, surface="acg:WoodFloor043")}

SPEC: dict = {"living_room": {
    "furniture_style": ("fstyle", KIT_LR),
    "wall_color": ("wallcol", WALL),
    "feature_wall": ("fwall", FEATURE),
    "flooring": ("floor3", FLOOR3),
    "upholstery": ("uphol", UPH_LR),
    "seating_config": ("seating", SEATING3),
    "layout_type": ("layout", LAYOUT3),
    "lighting_scheme": ("light3", LIGHT_LR),
    "window_treatment": ("window3", WINDOW3),
    "decor_theme": ("decor3", DECOR3),
}}


JEV_ALIAS = {"living_room": {
    ("furniture_style", "Scandinavian"): ("style", "Scandinavian"),
    ("furniture_style", "Industrial"): ("style", "Industrial"),
    ("furniture_style", "Mid-Century Modern"): ("style", "Mid-Century Modern"),
    ("furniture_style", "Traditional"): ("style", "Traditional"),
    ("furniture_style", "Rattan & Cane"): ("style", "Bohemian"),
    ("flooring", "Wide Plank Hardwood"): ("flooring", "Wide Plank Hardwood"),
    ("flooring", "Herringbone Parquet"): ("flooring", "Herringbone Parquet"),
    ("flooring", "Polished Concrete"): ("flooring", "Exposed Polished Concrete"),
    ("flooring", "Large Format Tile"): ("flooring", "Large Format Tile"),
    ("flooring", "Large Patterned Rug"): ("flooring", "Patterned Vintage Rug"),
    ("lighting_scheme", "Bright Daylight"): ("lighting_scheme", "Natural Light Maximizing"),
    ("lighting_scheme", "Warm Lamp Glow"): ("lighting_scheme", "Warm Layered Lamps"),
    ("lighting_scheme", "Large Pendant"): ("lighting_scheme", "Large Pendants"),
    ("lighting_scheme", "Cool Bright Overhead"): ("lighting_scheme", "Cool Architectural Overhead"),
    ("lighting_scheme", "Hidden Cove Glow"): ("lighting_scheme", "Soft Ambient Hidden"),
    ("window_treatment", "Sheer Curtains"): ("window_treatment", "Sheer Curtains"),
    ("window_treatment", "Linen Side Panels"): ("window_treatment", "Layered Linen Panels"),
    ("window_treatment", "Heavy Velvet Drapes"): ("window_treatment", "Heavy Velvet Drapes"),
    ("window_treatment", "Venetian Blinds"): ("window_treatment", "Industrial Blinds"),
    ("window_treatment", "Bamboo Roman Shades"): ("window_treatment", "Bamboo Roman Shades"),
    ("window_treatment", "Wooden Shutters"): ("window_treatment", "Wooden Shutters"),
    **{("seating_config", v): ("seating_config", v) for v in SEATING3},
}}


CUTAWAY_NEUTRAL = dict(cct=5200, W=80, win=400, wcct=6000, hdri="reading_room", hdri_s=0.6, ev=0.0)


EXPOSURE = {"living_room": 0.0}
WB_ALPHA = 0.7


WB_MODE = "camera"
WB_RESIDUAL = 0.25


KIT_FIXED = dict(kit="scandi", wood="acg:Wood049", rough=0.45, metal="black",
                 styles={"scandinavian": 0.5, "modern_minimalist": 0.5}, materials={"wood": 0.7, "fabric": 0.3})
UPH_FIXED = dict(col="#bfb3a0", pillow="#d6cab2", kind="linen", pref={"fabric": 1.0})
FIXED["headboard"] = "#a9adb1"
ROOM_FIXED = {"bedroom": {"fstyle": ("Fixed", KIT_FIXED), "uphol": ("Fixed", UPH_FIXED)}}
FEATURE_WALL_IDX = {"children_room": 3}


BED_FRAME = {"Solid Wood": dict(frame="wood"), "Upholstered Fabric": dict(frame="fabric"),
             "Metal Frame": dict(frame="metal")}
BEDDING = {
    "Crisp White": dict(col="#f4f4f2", throw="#e4e2dc", pillow="#ffffff"),
    "Sage Green": dict(col="#9fb096", throw="#7e9576", pillow="#b7c6ae"),
    "Slate Grey": dict(col="#5d646d", throw="#454b53", pillow="#7a828b"),
    "Navy Blue": dict(col="#2a4272", throw="#1f3157", pillow="#3d5a8c"),
    "Mustard Yellow": dict(col="#cda20a", throw="#a88408", pillow="#dcb52a"),

    "Patterned Quilt": dict(col="#b5482f", throw="#1f3b5a", pillow="#d9a441",
                            quilt=["#b5482f", "#1f3b5a", "#d9a441", "#2e5e4e", "#efe8dc"]),
}
STORAGE_BED = {"Built-in Wardrobe Wall": dict(kind="builtin"), "Freestanding Dresser": dict(kind="dresser"),
               "Open Bookshelves": dict(kind="open_shelves"), "Open Clothes Rail": dict(kind="rail"),
               "Under-Bed Drawers": dict(kind="underbed")}
LAYOUT_BED = {"Centred Symmetrical": dict(p="sym"), "Corner Bed": dict(p="corner"),
              "Sideways by the Window": dict(p="side"), "Raised Platform": dict(p="platform")}
LIGHT_BED = {
    "Bright Daylight": dict(LIGHT3["Bright Daylight"], hdri="reading_room"),
    "Warm Lamp Glow": dict(LIGHT3["Warm Lamp Glow"], fx=["table_lamps", "floor_lamp"], lamp_s=1.4, lamp_cct=2000),


    "Bedside Reading Lights": dict(cct=4000, W=80, win=0, wcct=6500, lamps=False, fx=["reading_arms"],
                                   hdri="photo_studio_01", hdri_s=0.3, ev=0.5, backdrop=NIGHT, arm_s=300.0,
                                   arm_cct=5600, arm_bulb=True),
    "Statement Chandelier": dict(cct=3000, W=100, win=0, wcct=6500, lamps=False, fx=["chandelier_low"],
                                 hdri="fireplace", hdri_s=0.3, ev=0.5, backdrop=NIGHT),
    "Hidden Cove Glow": dict(LIGHT3["Hidden Cove Glow"]),
}
FEATURE_BED = {"Plain Paint": None, "Patterned Wallpaper": FEATURE["Patterned Wallpaper"],
               "Wood Panelling": dict(slats="acg:Wood048", pitch=0.15, sw=0.142, depth=0.018),
               "Exposed Brick": FEATURE["Exposed Brick"],
               "Raw Concrete": dict(material="acg:Concrete024", tile=1.0, formwork=True)}

FLOOR_BED = {"Hardwood": dict(), "Plush Carpet": dict(), "Polished Concrete": dict(surface="acg:Concrete030"),
             "Herringbone Parquet": dict()}
DECOR_BED = {"Bare Surfaces": DECOR3["Bare Surfaces"], "Statement Art": DECOR3["Statement Pieces"],
             "Gallery Wall": dict(DECOR3["Gallery Wall"], art=9), "Indoor Jungle": DECOR3["Indoor Jungle"]}
WINDOW_BED = {k: WINDOW3[k] for k in ("Sheer Curtains", "Linen Side Panels", "Venetian Blinds", "Bamboo Roman Shades",
                                      "Wooden Shutters")}
SPEC["bedroom"] = {
    "wall_color": ("wallcol", WALL),
    "feature_wall": ("fwall", FEATURE_BED),
    "flooring_type": ("floor3", FLOOR_BED),
    "bed_frame_material": ("bedframe", BED_FRAME),
    "bedding": ("bedding", BEDDING),
    "storage_solution": ("storage3", STORAGE_BED),
    "furniture_layout": ("bedlayout", LAYOUT_BED),
    "lighting_scheme": ("light3", LIGHT_BED),
    "window_treatment": ("window3", WINDOW_BED),
    "decor_theme": ("decor3", DECOR_BED),
}
JEV_ALIAS["bedroom"] = {
    ("window_treatment", "Sheer Curtains"): ("window_treatment", "Sheer Curtains"),
}
EXPOSURE["bedroom"] = -0.3


PROCLIB = {"seating": False, "beds": False, "chairs": False, "tables": False, "storage": False, "shelving": False,
           "window": False, "lamps": False, "panelling": False, "rugs": False, "art": False, "fixtures": False}
