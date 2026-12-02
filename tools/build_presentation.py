"""Finishes (from 1500 Valleyridge_Material Specifications gadiraju changes.xlsx, latest 'Changed' rows win),
built-ins/fixtures traced from the stamped plan (A2.0), and placeholder furniture placed by rule.
Output: seed/presentation.json, merged into the model as non-structural data (finishes, items)."""
import json
SRC = 'Material Specifications (Etch Design Group, 8/12/2026, gadiraju changes)'
F = {
 'wood':      {'label': 'Dark white oak, wire brushed (owner selection)', 'pattern': 'plank', 'color': '#7b5637', 'direction': 'vertical', 'note': 'Owner chose dark white oak; the spec sheet still lists FL-01 Opt. A (Katmai hickory) and Opt. B (Cielo white oak). 7.5" x 74.8" planks per FL-01.'},
 'checker':   {'label': 'Leona 12x12 checkerboard, Marfil + Amani Bronze, diagonal', 'by': 'Edward Martin', 'pattern': 'checker', 'color': '#e9dcc4', 'color2': '#8b6b4c'},
 'powder':    {'label': 'Momenti Mosaic Puzzle Avorio, pearl matte (FT-02)', 'by': 'Marazzi', 'pattern': 'mosaic', 'color': '#ebe5da'},
 'primary':   {'label': 'Dorica greige 24x48, 1/3 running bond (FT-03)', 'by': 'Richards & Sterling', 'pattern': 'bond', 'color': '#cbc2b5'},
 'penny':     {'label': 'Fortune penny rounds (FT-04, shower floor)', 'by': 'Daltile', 'pattern': 'penny', 'color': '#d9d3c9'},
 'concrete':  {'label': 'Concrete (owner)', 'pattern': 'concrete', 'color': '#d3d1cc'},
 'epoxy':     {'label': 'Epoxy floor (owner)', 'pattern': 'epoxy', 'color': '#c9cbcd'},
}
M = {  # counters, cabinets, accents
 'quartzite': {'label': 'Taj Mahal quartzite, mitered waterfall (kitchen, changed)', 'color': '#f1ebe1', 'vein': '#c9b48e'},
 'fortress':  {'label': 'Pentalquartz Fortress, honed (CT-02)', 'color': '#e2e0dc'},
 'oak_cab':   {'label': 'White oak cabinets (kitchen, changed)', 'color': '#cdb38d'},
 'walnut':    {'label': 'Walnut tambour, T424 (WC-01)', 'color': '#6e4a30'},
 'thunder':   {'label': 'Thunder Gray SW 7645 cabinets (bar)', 'color': '#5d5b55'},
 'pearly':    {'label': 'Pearly White SW 7009 (mudroom)', 'color': '#efebe3'},
 'cream':     {'label': 'Portola Roman Clay, Jacket (cream plaster)', 'color': '#ece3d2'},
 'appliance': {'label': 'Appliance', 'color': '#c9cbcc'},
 'porcelain': {'label': 'Fixture', 'color': '#fbfbfa'},
 'black_tile':{'label': 'Kenridge Ribbon black fluted (shower walls, changed)', 'color': '#2b2a28'},
}
ROOMS = {'living_room': 'wood', 'dining_room': 'wood', 'kitchen': 'wood', 'bar': 'wood', 'pantry': 'wood', 'entry': 'wood',
         'master_bedroom': 'wood', 'master_closet': 'wood', 'office': 'wood', 'linen': 'wood',
         'mudroom': 'checker', 'laundry': 'checker', 'bath': 'powder', 'master_bathroom': 'primary',
         'carport': 'epoxy', 'covered_porch': 'concrete', 'back_deck': 'concrete'}
def B(x0, y0, x1, y1): return [[x0, y0], [x1, y0], [x1, y1], [x0, y1]]
# tiled floors traced from the stamped plan (room interiors); everything else inside the house is wood
FLOOR_AREAS = {
 'mudroom': [B(294.4, 673.3, 414.4, 740.7)],
 'bath': [B(419.3, 188.9, 517.1, 250.7)],
 'master_bathroom': [B(284.9, 11, 414.4, 136.7), B(414.4, 115.1, 455, 136.7), B(418.9, 11, 455.6, 72.9)],
}
LABEL_AT = {'living_room': [262, 440], 'office': [622, 162], 'laundry': [311, 724], 'mudroom': [380, 700], 'dining_room': [222, 632],
            'master_bedroom': [185, 150], 'kitchen': [366, 560], 'carport': [546, 556], 'back_deck': [82, 410], 'covered_porch': [494, 360]}
SPECS = {  # what the room panel lists, straight from the sheet
 'living_room': ['FL-01 floor', 'Fireplace: cream Roman Clay plaster (Opt. B; cladding switched to cream)', 'Walls: Snowbound SW 7004'],
 'kitchen': ['FL-01 floor', 'Island + perimeter + splash: Taj Mahal quartzite, 3" mitered edge, waterfall', 'Cabinets: all white oak (changed)', 'Island accent: walnut tambour T424 (WC-01)', 'Vent hood: cream Roman Clay plaster'],
 'bar': ['FL-01 floor', 'Countertop: Fortress honed (CT-02), 4" slabsplash', 'Backsplash: Stonework fluted Vanilla 12x24 honed marble (changed)', 'Cabinets: Thunder Gray SW 7645'],
 'pantry': ['Wood floor continues (changed)', 'Shelving: thick white oak shelves, possibly countertop + shelves (changed)'],
 'mudroom': ['Floor: Leona 12x12 checkerboard, Marfil + Amani Bronze, diagonal (changed)', 'Drop zone accent wall: walnut tambour T424', 'Cabinets: Pearly White SW 7009'],
 'laundry': ['Floor: same as mudroom (owner)'],
 'bath': ['Floor: Momenti Mosaic Puzzle Avorio (FT-02)', 'Countertop: Fortress honed, large mitered edge', 'Vanity: Tidal Wood MW 415', 'Wallpaper: Brentano Alchemy, Chateau', 'Mirror: Brooks Walnut 36x24'],
 'master_bathroom': ['Floor: Dorica greige 24x48, 1/3 running bond (FT-03)', 'Shower floor: Fortune penny rounds (FT-04)', 'Shower walls + tub ledge: Kenridge Ribbon black fluted 24x48 (changed)', 'Countertop: Fortress honed', 'Vanity: Iron Ore SW 7069', 'Trim: Schluter Rondec graphite', 'Chandelier: Matthews, brass + linen, over tub', 'Mirrors: Colca black, 38x24 (2)'],
}
def R(id, x0, y0, x1, y1, kind, mat, layer, label=None, **kw):
    return {'id': id, 'kind': kind, 'layer': layer, 'material': mat, 'poly': [[x0, y0], [x1, y0], [x1, y1], [x0, y1]], 'label': label, **kw}
items = [
 # ---- traced from the stamped plan (A2.0)
 R('k_perim', 390.4, 480, 414.4, 668.9, 'counter', 'quartzite', 'builtin', source='plan'),
 R('k_fridge', 388.5, 612.9, 414.4, 649.3, 'fridge', 'appliance', 'builtin', 'fridge', source='plan'),
 R('k_range', 390.4, 541, 414.4, 577, 'range', 'appliance', 'builtin', '36" range', source='plan'),
 R('k_island', 294.4, 507.1, 342.7, 611.1, 'island', 'quartzite', 'builtin', source='plan', accent='walnut', accent_side='w'),
 R('k_sink', 320.4, 542.9, 340.7, 575.6, 'sink', 'porcelain', 'fixture', source='plan'),
 R('builtin18', 274.4, 651.1, 342.7, 668.9, 'cabinet', 'oak_cab', 'builtin', '18" built-in', source='plan'),
 R('bar_ctr', 226.7, 717.8, 287.8, 740.7, 'counter', 'fortress', 'builtin', source='plan', cab='thunder'),
 R('bar_sink', 237, 721.1, 252.7, 732.7, 'sink', 'porcelain', 'fixture', source='plan'),
 R('bar_wine', 263, 719, 286.5, 739.5, 'wine', 'appliance', 'builtin', 'wine', source='plan'),
 {'id': 'pantry_shelves', 'kind': 'shelves', 'layer': 'builtin', 'material': 'oak_cab', 'source': 'plan',
  'poly': [[144.4, 673.8], [205.1, 673.8], [205.1, 683.3], [156.7, 683.3], [156.7, 734.4], [227.8, 734.4], [227.8, 740.4], [144.4, 740.4]]},
 R('washer', 297, 711, 326, 737.8, 'washer', 'appliance', 'fixture', 'W', source='plan'),
 R('dryer', 297, 682.2, 326, 708.9, 'washer', 'appliance', 'fixture', 'D', source='plan'),
 R('mud_bench', 360, 728.4, 414.4, 740.7, 'bench', 'pearly', 'builtin', 'bench', source='plan', accent='walnut', accent_side='n'),
 R('fireplace', 220, 240.4, 291, 259.3, 'fireplace', 'cream', 'builtin', 'gas fireplace', source='plan'),
 R('pr_vanity', 419.3, 228.4, 481.1, 250.7, 'counter', 'fortress', 'builtin', source='plan'),
 R('pr_sink', 441.6, 233, 457.1, 246, 'sink', 'porcelain', 'fixture', source='plan'),
 R('pr_wc', 490, 218.9, 510.4, 247.8, 'toilet', 'porcelain', 'fixture', source='plan', tank='n'),
 R('mb_vanity', 284.9, 115.1, 414.4, 136.7, 'counter', 'fortress', 'builtin', source='plan'),
 R('mb_sink1', 318.4, 118.9, 334, 131.8, 'sink', 'porcelain', 'fixture', source='plan'),
 R('mb_sink2', 365.3, 118.9, 380.9, 131.8, 'sink', 'porcelain', 'fixture', source='plan'),
 R('linen', 414.4, 115.1, 454.9, 136.7, 'shelves_box', 'pearly', 'builtin', 'linen', source='plan'),
 R('mb_tub', 287.8, 17.8, 354, 48.9, 'tub', 'porcelain', 'fixture', source='plan'),
 R('mb_shower', 356.7, 11.1, 414.4, 62.2, 'shower', 'penny', 'fixture', source='plan', walls='black_tile'),
 R('mb_wc', 427, 11, 447, 40, 'toilet', 'porcelain', 'fixture', source='plan', tank='s'),
 {'id': 'closet_shelves', 'kind': 'shelves', 'layer': 'builtin', 'material': 'oak_cab', 'source': 'stand-in (closet system not specified)',
  'poly': [[460, 11], [544, 11], [544, 136.7], [460, 136.7], [460, 112], [520, 112], [520, 35], [460, 35]]},
 R('mb_bed', 146.2, 33.3, 224.4, 113.8, 'bed', 'linen_white', 'furniture', source='plan (bed shown on A2.0)', head='s'),
 R('ns1', 122, 31.1, 140.4, 50.7, 'nightstand', 'walnut', 'furniture', source='plan'),
 R('ns2', 230.4, 31.1, 248.2, 50.7, 'nightstand', 'walnut', 'furniture', source='plan'),
 R('dining_table', 205.6, 523.3, 240, 594.4, 'table', 'walnut', 'furniture', source='plan (table shown on A2.0)', seats=8),
 # ---- placeholder furniture, placed by rule (checked by engine.placement)
 R('rug_lr', 190, 270, 330, 390, 'rug', 'rug', 'furniture', source='placeholder'),
 R('sofa', 207, 342, 303, 378, 'sofa', 'sofa', 'furniture', source='placeholder', back='n', group='sectional'),
 R('sofa_ret', 303, 300, 339, 378, 'sofa', 'sofa', 'furniture', source='placeholder', back='e', group='sectional'),
 {'id': 'coffee', 'kind': 'round_table', 'layer': 'furniture', 'material': 'walnut', 'source': 'placeholder', 'center': [262, 312], 'r': 18},
 R('chair_lr', 196, 290, 226, 320, 'armchair', 'leather', 'furniture', source='placeholder', back='w'),
 R('tv', 228, 259.3, 283, 262.3, 'tv', 'tv', 'furniture', 'TV over fireplace', source='placeholder', tall=True),
 *[R(f'stool{i}', 280, 520 + i * 22, 292, 532 + i * 22, 'stool', 'oak_cab', 'furniture', source='placeholder') for i in range(4)],
 R('desk', 605, 95, 665, 125, 'desk', 'walnut', 'furniture', source='placeholder', group='desk'),
 {'id': 'desk_chair', 'kind': 'round_chair', 'layer': 'furniture', 'material': 'leather', 'source': 'placeholder', 'center': [635, 80], 'r': 10, 'group': 'desk'},
 R('rug_off', 590, 55, 680, 140, 'rug', 'rug', 'furniture', source='placeholder'),
 R('porch_ch1', 452, 290, 476, 314, 'armchair', 'leather', 'furniture', source='placeholder', back='w'),
 R('porch_ch2', 512, 290, 536, 314, 'armchair', 'leather', 'furniture', source='placeholder', back='e'),
 {'id': 'porch_tbl', 'kind': 'round_table', 'layer': 'furniture', 'material': 'walnut', 'source': 'placeholder', 'center': [494, 302], 'r': 10},
 R('deck_ch1', 50, 300, 74, 324, 'armchair', 'leather', 'furniture', source='placeholder', back='s'),
 R('deck_ch2', 90, 300, 114, 324, 'armchair', 'leather', 'furniture', source='placeholder', back='s'),
 {'id': 'deck_tbl', 'kind': 'round_table', 'layer': 'furniture', 'material': 'walnut', 'source': 'placeholder', 'center': [82, 340], 'r': 9},
 R('car1', 448, 672, 636, 744, 'car', 'car_dark', 'furniture', source='placeholder', optional=True, front='w'),
 R('car2', 448, 574, 636, 646, 'car', 'car_light', 'furniture', source='placeholder', optional=True, front='w'),
 *[{'id': f'plant{i}', 'kind': 'plant', 'layer': 'furniture', 'material': 'plant', 'source': 'placeholder', 'center': c, 'r': 9} for i, c in enumerate([[152, 650], [106, 64], [655, 25], [150, 284]])],
]
M.update({'linen_white': {'label': 'bedding', 'color': '#f4f1ec'}, 'rug': {'label': 'rug', 'color': '#ebe5d9'}, 'sofa': {'label': 'sofa', 'color': '#e7e1d6'},
          'leather': {'label': 'leather chair', 'color': '#9a6a45'}, 'tv': {'label': 'TV', 'color': '#222'}, 'plant': {'label': 'plant', 'color': '#5d7f4a'},
          'car_dark': {'label': 'car', 'color': '#3b3d40'}, 'car_light': {'label': 'car', 'color': '#e9eaeb'}})
json.dump({'version': 6, 'source': SRC, 'finishes': F, 'materials': M, 'room_finish': ROOMS, 'room_specs': SPECS, 'floor_areas': FLOOR_AREAS, 'label_at': LABEL_AT, 'items': items}, open('seed/presentation.json', 'w'), indent=1)
print(len(items), 'items')
