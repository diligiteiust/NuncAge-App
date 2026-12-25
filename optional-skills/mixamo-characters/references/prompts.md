# Texts that work

FLUX.2 klein follows plain sentences. Say what to see, not what to avoid, except in repairs.

## 1. The front (`prompt.txt`)
> **Julian, a confident handsome adult businessman, about thirty-five years old,** high quality anime game character with a soft 3D render
> look and clean smooth surfaces. Full body from head to feet, front view, looking straight at the viewer, symmetrical relaxed A-pose
> with straight arms held well away from the body, flat open hands, legs slightly apart. **Short neat chestnut brown hair combed back to
> the side, forehead visible, clean shaven, strong jaw, normal human ears visible. Warm hazel eyes open, friendly confident expression,
> closed mouth, clearly drawn eyebrows. Athletic natural adult male proportions with broad shoulders, about seven and a half heads tall.
> He wears a close-fitting white dress shirt …** Bare hands. The open hands hang flat with the palms facing the viewer, each with four
> straight fingers and one thumb, all five clearly apart, thumbs pointing outward away from the body. Even flat light, plain light grey
> background.

Change the bold parts. Keep one style sentence for the whole cast. What helps later:
- **Closed mouth, open eyes, visible eyebrows.** Expressions are drawn over them.
- **Close-fitting clothes**, hair off the arms. Loose sleeves, capes and long skirts tear when the arms move.
- **No tail** (`prepare.py` can add one with bones), nothing in the hands, nothing hanging near the hands.
- "clean smooth surfaces" also makes the hair smooth, like plastic. For more natural hair, say "hair with fine visible strands, matte".
- Say the heads-tall number for unusual bodies ("only about four and a half heads tall" for a dwarf).

## 2. The pose (`pose.txt`)
> The same character with the same face, hair, clothes, colors, proportions and style as in the reference image, front view, full body
> from head to feet, same size in the frame. Only the pose changes: both arms are straight and stretched out to the sides, sloping down at
> 45 degrees, with a wide gap between the arms and the body. Both hands are wide open and flat like a stop sign, palms facing the viewer,
> five straight fingers spread apart, clearly separated, thumbs pointing up. Legs slightly apart. Plain light grey background without
> shadows, even flat light.

If a hand is cut off at the edge, use "drawn a little smaller, so that both arms and hands are completely inside the picture" instead of
"same size in the frame".

To repair one thing: "The same … . \<what is different\>. Keep everything else exactly the same as in the reference image: pose, hands,
clothes, colors, size and position."

## 3. The back
> Both hands are seen from behind: the backs of the hands with knuckles, five spread fingers each, no palms. The back of the head shows
> only hair, no face.

FLUX often draws palms anyway. That is what `backs.py` is for.

## 8. The clean face
> Keep this picture exactly as it is: same face, same position, same size, same expression, same hair, same colors, same background. Only
> repair the painting: smooth clean skin without hard edges, scratches or specks, and clean brown eyes with one round black pupil and one
> small white highlight each. Mouth closed.

Name everything that must stay. Without "same short ginger stubble beard on jaw, chin and upper lip", the beard was gone. Compare the
result with `face.png`: nothing may have moved, not even by a few pixels.

## 10. Finer hair
> Repaint only the hair as natural matte dark brown hair made of many fine individual strands that follow the direction of the hairstyle,
> with thin darker gaps and subtle lighter brown strands, like in a high quality animated film. Soft diffuse light, no glossy highlights,
> no plastic, no clay. No loose flyaway hairs outside of the hairstyle. Keep the same brown color, the outline of the hair, the head, face,
> ears, clothes and gray background exactly the same.

FLUX makes the hair lighter or gray. `tint.py` brings the old color back.
