# Clothes, weapons, and props

Clothes only fit the body shape they were made for. If a cast should share clothes, give its characters the same few shapes (male, female,
dwarf …) and draw them in plain close-fitting clothes. Things that don't bend fit everyone.

## A weapon or a prop
1. `furnace.py thing <title> prompt.txt <folder> 1 2 3`: the whole thing, from the side, upright, plain background.
2. `furnace.py solid <title> front.png <folder> <height> <faces>`: the model.
3. `gear.py item.glb out.glb height grip_x,grip_y,grip_z turn`: the place where the hand holds it becomes the zero point.
4. In the program: add it to the bone `RightHand` (or `Hips`, `Spine2` when it is carried), and set place and turn by looking at pictures.

## A piece of clothing
1. `photo.py body.glb <folder>`: pictures of the body, exactly 2 meters high.
2. Draw the piece worn on that picture (`furnace.py edit`), and the piece alone. `measure.py` compares both and prints where it sits.
3. `furnace.py solid` makes the model. If it was drawn alone, `tailor.py` puts it into the body's pose first.
4. `fit.py` lays it on the body, gives it the body's bones, and writes `.hide`: one bit for each body triangle that it covers.
5. `layers.py` does the same between pieces, such as a jacket over a shirt.
6. In the program: bind the mesh to the body's own bones (same names) with its own `boneInverses`, and leave out the covered triangles of the body.
   Without that, skin pokes through when it moves.

Changing a body later means fitting its clothes again.
