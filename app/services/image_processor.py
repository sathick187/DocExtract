from PIL import Image

def preprocess_image(file_path: str):

    image = Image.open(file_path)

    image = image.convert("RGB")

    max_size = (2000, 2000)

    image.thumbnail(max_size)

    return image