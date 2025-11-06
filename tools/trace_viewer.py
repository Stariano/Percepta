import base64, io, json, os, sys
from PIL import Image, ImageDraw

def draw_nodes(img, nodes, out_path):
  im = img.copy()
  draw = ImageDraw.Draw(im)
  for n in nodes:
    x,y,w,h = n["bbox"]
    draw.rectangle([x,y,x+w,y+h], outline=(0,255,0), width=2)
  im.save(out_path)

def main(path, run_idx=0):
  rec = json.loads(open(path, "r", encoding="utf-8").read())
  run = rec["runs"][run_idx]
  dataurl = run["obs"]["screenshot"]
  assert dataurl.startswith("data:image/png;base64,")
  b64 = dataurl.split(",",1)[1]
  img = Image.open(io.BytesIO(base64.b64decode(b64)))
  out = os.path.splitext(path)[0] + f".run{run_idx}.png"
  draw_nodes(img, run["obs"]["nodes"], out)
  print("wrote", out)

if __name__ == "__main__":
  main(sys.argv[1], int(sys.argv[2]) if len(sys.argv)>2 else 0)
