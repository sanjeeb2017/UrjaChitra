"""Cut out the supplied chat.png without regenerating or recolouring its pixels."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
source = Image.open(ROOT / 'chat.png').convert('RGBA')
if source.size != (437, 552):
    raise ValueError('The contour is for the original 437 x 552 chat.png.')

# Cubic outline of the leaf bulb, including its screw base. Supersampling
# preserves the thin glass rim while removing the rectangular background.
start = (377, 21)
curves = [
    ((390, 13), (381, 43), (374, 63)),
    ((363, 101), (372, 140), (377, 178)),
    ((389, 246), (366, 300), (331, 339)),
    ((303, 366), (274, 385), (266, 414)),
    ((263, 424), (264, 432), (264, 441)),
    ((270, 449), (263, 457), (267, 466)),
    ((270, 481), (261, 501), (244, 515)),
    ((237, 534), (207, 538), (193, 525)),
    ((182, 513), (165, 499), (164, 484)),
    ((165, 466), (160, 446), (162, 431)),
    ((151, 419), (151, 395), (135, 384)),
    ((112, 369), (89, 397), (62, 404)),
    ((48, 408), (33, 412), (37, 400)),
    ((61, 379), (76, 361), (68, 340)),
    ((48, 298), (43, 253), (49, 212)),
    ((54, 163), (76, 125), (113, 98)),
    ((153, 69), (192, 59), (236, 56)),
    ((299, 51), (336, 48), (377, 21)),
]
points = [start]
for c1, c2, end in curves:
    origin = points[-1]
    for step in range(1, 65):
        t = step / 64
        points.append(tuple((1-t)**3*origin[i] + 3*(1-t)**2*t*c1[i]
                            + 3*(1-t)*t*t*c2[i] + t**3*end[i] for i in (0, 1)))
mask = Image.new('L', (source.width*4, source.height*4))
ImageDraw.Draw(mask).polygon([(round(x*4), round(y*4)) for x, y in points], fill=255)
mask = mask.resize(source.size, Image.Resampling.LANCZOS).filter(ImageFilter.GaussianBlur(.55))
source.putalpha(mask)
source = source.crop((30, 12, 393, 540))
target = ROOT / 'frontend/public/bijili-leaf.png'
source.save(target, optimize=True)
print('Saved frontend/public/bijili-leaf.png with transparent background.')
