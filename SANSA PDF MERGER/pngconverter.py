from PIL import Image

img = Image.open("assets/pdflogo.png").convert("RGBA")

# Pad the image into a square canvas so it isn't squished
max_dim = max(img.size)
square_img = Image.new("RGBA", (max_dim, max_dim), (0, 0, 0, 0))
offset = ((max_dim - img.width) // 2, (max_dim - img.height) // 2)
square_img.paste(img, offset)

# Save with standard Windows icon resolutions
square_img.save(
    "assets/sansa-logo.ico",
    format="ICO",
    sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
)
print("Saved assets/sansa-logo.ico")
