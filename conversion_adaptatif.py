import cv2
import argparse
import numpy as np
import os
# Désentrelacement adaptatif
# 1. Sauvegarde l'image précédente -> image_before ligne : 192
# 2. Separation en block de l'image actuel
# 3. comparaison entre l'image actuel et l'image précédente
# 4. choix entre weaves et bob

# Information  pour savoir de combien on sépare l'image pour les blocks
BLOCK_HEIHT_DIVISEUR = 8
BLOCK_WIDTH_DIVISEUR = 8

def desentrelacement_comparaison(actual, comparaison, seuil):
    """
    :param actual: field that we are actually threating
    :param comparaison: comparaison for the field we threat
    :param seuil: seuil that we set to know if it is a weaves or a blob
    :return: for each block if we  have to do a bob or a weaves
    """
    return np.mean(np.abs(actual.astype(np.float32) - comparaison.astype(np.float32)), axis=(-2, -1)) > seuil

def _desentrelacement_adaptatif(traite, comparaison, weave_top,weave_bottom,seuil):
    """
    :param traite:  field that we are actually threating
    :param comparaison:  comparaison for the field we threat
    :param weave_top:  for the weaves case top
    :param weaves_bottom:  for the weaves case bottom
    :param seuil: seuil that we set to know if it is a weaves or a blob
    :return:
    """
    comparaison =  desentrelacement_comparaison(traite,comparaison,seuil)
    blob = np.repeat(traite,2,axis=-2)
    weaves_shape = weave_top.shape[:2] + (weave_top.shape[-2] * 2,weave_top.shape[-1])
    weaves = np.stack((weave_top,weave_bottom),axis=-2).reshape(weaves_shape)
    return np.where(comparaison[...,None,None],blob,weaves)

def read_pgm(file_in):
    with open(file_in, "rb") as input:  # read pgm
        input.read(2)  # magic number
        input.read(1)  # separator
        width = int(input.read(3))
        input.read(1)  # separator
        height = int(input.read(3))
        input.read(1)  # separator
        max_value = input.read(3)
        input.read(1)  # separator

        pixels = np.frombuffer(input.read(), dtype=np.uint8).reshape(height, width)

    chroma_width = int(width) // 2
    Y_height = int(height) * 2 // 3
    width = int(width)

    Y = pixels[:Y_height]  # Y_height firsts row, all thje columns
    # Y = bytearray()
    # for i in range(Y_height):
    #     for j in range(int(width)):
    #         Y.append(pixels[i, j])

    U = pixels[Y_height:, :chroma_width]
    # U = bytearray()
    # for i in range(chroma_heigth):
    #     for j in range(chroma_width):
    #         U.append(pixels[Y_height + i, j])

    V = pixels[Y_height:, chroma_width:]
    # V = bytearray()
    # for i in range(chroma_heigth):
    #     for j in range(chroma_width, chroma_width * 2):
    #         V.append(pixels[Y_height + i, j])

    return Y, U, V, Y_height, width, chroma_width, max_value





def YUV_to_RGB(Y, U, V, Y_height, width, chroma_width, max_value):
    Y = Y.astype(np.float32) - 16
    U = U.astype(np.float32) - 128
    V = V.astype(np.float32) - 128

    U = np.repeat(U, 2, axis=1)
    V = np.repeat(V, 2, axis=1)

    R = Y * 1.164 + 1.596 * V
    G = Y * 1.164 - U * 0.392 - V * 0.813
    B = Y * 1.164 + 2.017 * U

    R = np.clip(np.round(R), min=0, max=int(max_value))
    G = np.clip(np.round(G), min=0, max=int(max_value))
    B = np.clip(np.round(B), min=0, max=int(max_value))

    img = np.stack((B, G, R), axis=-1)
    return img.astype(np.uint8)


def desentrelacement_UV(field, top_field_first):
    top = field[0::2, :]
    bottom = field[1::2, :]

    top = cv2.resize(
        top, (top.shape[1], top.shape[0] * 2), interpolation=cv2.INTER_LINEAR
    )
    bottom = cv2.resize(
        bottom, (bottom.shape[1], bottom.shape[0] * 2), interpolation=cv2.INTER_LINEAR
    )

    top = np.repeat(top, 2, axis=0)
    bottom = np.repeat(bottom, 2, axis=0)

    return (top, bottom) if top_field_first else (bottom, top)


def upsample_UV(field):
    return cv2.resize(
        field, (field.shape[1], field.shape[0] * 2), interpolation=cv2.INTER_LINEAR
    )


def desentrelacement_Y(field, top_field_first):
    top = field[0::2, :]
    bottom = field[1::2, :]
    top = np.repeat(top, 2, axis=0)
    bottom = np.repeat(bottom, 2, axis=0)

    return (top, bottom) if top_field_first else (bottom, top)




def desentrelacement_adaptatif(actual,before,top_field_first,seuil):
    if top_field_first:
        top = _desentrelacement_adaptatif(actual[0],before[0],actual[0],before[1],seuil)
        bottom = _desentrelacement_adaptatif(actual[1],before[1],actual[0],actual[1],seuil)
        return (top,bottom)
    else:
        bottom = _desentrelacement_adaptatif(actual[1], before[1],before[0], actual[1], seuil)
        top = _desentrelacement_adaptatif(actual[0], before[0], actual[0], actual[1], seuil)
        return (bottom,top)

def desentrelacement_adaptatif_UV(field_actual,field_before,top_field_first,seuil):
    top_actual = field_actual[0]
    bottom_actual = field_actual[1]

    top_before = field_before[0]
    bottom_before = field_before[1]

    top_actual = cv2.resize(
        top_actual, (top_actual.shape[1], top_actual.shape[0] * 2), interpolation=cv2.INTER_LINEAR
    )
    bottom_actual = cv2.resize(
        bottom_actual, (bottom_actual.shape[1], bottom_actual.shape[0] * 2), interpolation=cv2.INTER_LINEAR
    )

    top_before = cv2.resize(
        top_before, (top_before.shape[1], top_before.shape[0] * 2), interpolation=cv2.INTER_LINEAR
    )
    bottom_before = cv2.resize(
        bottom_before, (bottom_before.shape[1], bottom_before.shape[0] * 2), interpolation=cv2.INTER_LINEAR
    )
    field_actual = (to_block(top_actual), to_block(bottom_actual))
    field_before = (to_block(top_before),to_block(bottom_before))
    return desentrelacement_adaptatif(field_actual,field_before,top_field_first,seuil)



def to_block(field: np.ndarray) -> np.ndarray:
    """
    :param field: image
    :return:  a list representing the images as block
    """
    height, width = field.shape[:2]
    block_height = BLOCK_HEIHT_DIVISEUR
    block_width = BLOCK_WIDTH_DIVISEUR
    if BLOCK_HEIHT_DIVISEUR > height or BLOCK_HEIHT_DIVISEUR == 0:
        block_height = height
    if BLOCK_WIDTH_DIVISEUR > width or BLOCK_WIDTH_DIVISEUR == 0:
        block_width = width

    nbre_block_height, nbre_block_width = height // block_height, width // block_width
    field = field[: (nbre_block_height *  block_height), : (nbre_block_width * block_width)]
    return field.reshape(nbre_block_height, block_height, nbre_block_width, block_width).swapaxes(1,2)

def from_block(field: np.ndarray) -> np.ndarray:
    shape = (field.shape[0] *field.shape[-2], field.shape[1] * field.shape[-1])
    return field.swapaxes(1,2).reshape(shape[0],shape[1])

def get_img_info(path):
    """
    :param path:  path of the file
    :return: informations of the top and bottom
    """
    # récupération de la partie top et bottom
    Y, U, V, Y_height, width, chroma_width, max_value = read_pgm(path)
    top = [to_block(Y[0::2, :]), U[0::2, :], V[0::2, :]]
    bottom = [to_block(Y[1::2, :]), U[1::2, :], V[1::2, :]]

    return {"Y":(top[0], bottom[0]),
            "U": (top[1], bottom[1]),
            "V": (top[2],bottom[2])}

def convert(file_in, adaptatif, flags, top_field_first_option,img_before,seuil):
    progressive_frame, top_field_first, reapeat_first_field = None, None, None
    Y, U, V, Y_height, width, chroma_width, max_value = read_pgm(file_in)
    if adaptatif:
        if flags:
            flags = flags.split(" ")
            progressive_frame, top_field_first, reapeat_first_field = (
                int(flags[0]),
                int(flags[1]),
                int(flags[2]),
            )
            top_field_first = (
                top_field_first_option
                if (top_field_first_option is not None)
                else top_field_first
            )
            if not progressive_frame:
                top_Y, bottom_Y, top_U, bottom_U, top_V, bottom_V = (None,None,None,None,None,None)
                if img_before is not None:
                    print("Image" + file_in)
                    img_actual = get_img_info(file_in)
                    top_Y, bottom_Y = desentrelacement_adaptatif(img_actual["Y"],img_before["Y"],top_field_first,seuil)
                    top_U, bottom_U = desentrelacement_adaptatif_UV(img_actual["U"],img_before["U"],top_field_first,seuil)
                    top_V, bottom_V = desentrelacement_adaptatif_UV(img_actual["V"],img_before["V"],top_field_first,seuil)

                    top_Y = from_block(top_Y)
                    bottom_Y = from_block(bottom_Y)
                    top_U = from_block(top_U)
                    bottom_U = from_block(bottom_U)
                    top_V = from_block(top_V)
                    bottom_V = from_block(bottom_V)
                else:
                    Y, U, V, Y_height, width, chroma_width, max_value = read_pgm(file_in)
                    top_Y, bottom_Y = desentrelacement_Y(Y, top_field_first)
                    top_U, bottom_U = desentrelacement_UV(U, top_field_first)
                    top_V, bottom_V = desentrelacement_UV(V, top_field_first)

                img_top = YUV_to_RGB(
                    top_Y, top_U, top_V, Y_height, width, chroma_width, max_value
                )
                img_bottom = YUV_to_RGB(
                    bottom_Y,
                    bottom_U,
                    bottom_V,
                    Y_height,
                    width,
                    chroma_width,
                    max_value,
                )
                return [img_top, img_bottom]
    img = YUV_to_RGB(
            Y, upsample_UV(U), upsample_UV(V), Y_height, width, chroma_width, max_value
    )
    return [img]


def write_file(file_out, max_value, img):
    height, width, _ = img.shape
    rgb = img[:, :, ::-1].reshape(-1, 3)
    with open(file_out, "w") as f:
        f.write(f"P3\n{width} {height}\n{max_value}\n")
        np.savetxt(f, rgb, fmt="%d")


def display_image(img, ips=1):
    cv2.imshow("Image", img)  # display image
    cv2.waitKey(round(max(1, 1000 / ips)))


def handle_directories(input, out, save, display, ips, adaptatif, top_field_first,seuil):
    if not os.path.exists(input):
        raise Exception("Invalid path")

    data_dir = input if os.path.isdir(input) else (os.path.dirname(input) or ".")
    flags = None
    flags_file = os.path.join(data_dir, "flags.txt")
    if  adaptatif and os.path.exists(flags_file):
        with open(flags_file, "r") as f:
            flags = f.readlines()

    if os.path.isfile(input):
        flag = None
        base = os.path.splitext(os.path.basename(input))[0]
        if flags is not None and base.isdigit() and int(base) < len(flags):
            flag = flags[int(base)]
        imgs = convert(input, adaptatif, flag, top_field_first,None,seuil)
        if save:
            name, ext = os.path.splitext(out)
            write_file(f"{name}{ext}", 255, imgs[0])
            if len(imgs) == 2:
                write_file(f"{name}_1{ext}", 255, imgs[1])
        if display:
            for img in imgs:
                display_image(img, ips * len(imgs))
    else:
        if save and not os.path.exists(out):
            os.makedirs(out)
        image_pile = []

        names = os.listdir(input)
        sorted_names = []
        for name in names:
            if not name.endswith(".pgm"):
                continue
            sorted_names.append(int(name.split(".")[0]))  # remove extention

        sorted_names = sorted(sorted_names)
        index_img = 0

        img_before = None # sauvegarde de l'image précédente

        for i, e in enumerate(sorted_names):
            if i % 10 == 0:
                print(f"image {i}...")
            e = str(e)
            e += ".pgm"
            flag = None
            if flags is not None:
                flag = flags[i]
            img_path = os.path.join(input,e)
            imgs_actual = convert(img_path, adaptatif, flag, top_field_first,img_before,seuil) # image actuel
            img_before = get_img_info(img_path)
            if save:
                output_name = os.path.join(out, str(index_img) + ".ppm")
                index_img += 1
                write_file(output_name, 255, imgs_actual[0])
                if len(imgs_actual) == 2:  # bob
                    output_name = os.path.join(out, str(index_img) + ".ppm")
                    index_img += 1
                    write_file(output_name, 255, imgs_actual[1])
            if display:
                for img in imgs_actual:
                    image_pile.append((img, ips * len(imgs_actual)))
        if display:
            for image, image_ips in image_pile:
                display_image(image, image_ips)
            cv2.destroyAllWindows()
        print("Done :)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("file_in")
    parser.add_argument("--save", nargs="?", const="", default=None)
    parser.add_argument("--display", action="store_true")
    parser.add_argument("--ips", type=int, default=None)
    parser.add_argument("--bottom_field_first", action="store_true", default=None)
    parser.add_argument("--adaptatif", action="store_true")
    parser.add_argument("--seuil",type=float,default=15)
    args = parser.parse_args()
    data_dir = (
        args.file_in
        if os.path.isdir(args.file_in)
        else (os.path.dirname(args.file_in) or ".")
    )
    frame_period = os.path.join(data_dir, "frame_period.txt")
    ips = args.ips
    if ips is None and os.path.exists(frame_period):
        with open(frame_period, "r") as fp:
            ips = round(27000000 / float(fp.read()))
    elif args.ips is None:
        ips = 25
    if os.path.isdir(args.file_in):
        default_out = "out"
    else:
        default_out = "out.ppm"
    if args.save == "" or (args.save is None and not args.display):
        args.save = default_out

    handle_directories(
        args.file_in,
        args.save,
        args.save is not None,
        args.display,
        ips,
        args.adaptatif,
        (not args.bottom_field_first)
        if (args.bottom_field_first is not None)
        else None,seuil=args.seuil
    )
