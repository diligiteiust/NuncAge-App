# From the cleaned model to a light body on Mixamo's skeleton, and a picture of its face.
#   zsh scripts/body.sh <folder with joined.glb> <face bottom,size> [triangles]
# Tries the skeleton again until all 52 bones are there. Writes shell.glb, named.glb, body.glb and face.png.
H=${0:A:h}; A=${1:A}; export PYTHONDONTWRITEBYTECODE=1; P=${FURNACE_PYTHON:-${ASSETFURNACE:-$HOME/image-to-3dlab}/.venv/bin/python}
b() { blender -b --factory-startup -P $H/$1.py -- ${@:2} 2>&1 | grep -E "SHELL|MODEL|BONES|rror|line "; }
rm -f $A/named.glb; b shell $A/joined.glb $A/shell.glb
for i in 1 2 3 4 5 6; do
  $P $H/furnace.py rig $A/shell.glb $A/rig$i.glb 1 2>&1 | grep -v waiting | tail -1
  r=$(b bones $A/rig$i.glb $A/named$i.glb | grep BONES); echo "try $i: $r" | cut -c1-300
  case "$r" in *"missing []"*) cp $A/named$i.glb $A/named.glb; break;; esac
done
[ -f $A/named.glb ] || { echo "No complete skeleton. Look at the hands of joined.glb."; exit 1; }
b prepare $A/shell.glb $A/named.glb $A/body.glb ${3:-50000} $A/face.png - - $2
