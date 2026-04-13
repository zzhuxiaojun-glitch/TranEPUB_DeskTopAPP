"""
epub_engine.py — EPUB 3 Fixed-Layout 生成引擎
纯 Python 实现，仅依赖标准库 + Pillow
"""

import os
import re
import uuid
import zipfile
import struct
from pathlib import Path
from datetime import datetime

IMAGE_EXTS = {'.jpg', '.jpeg', '.png', '.webp', '.gif', '.bmp'}

MEDIA_TYPES = {
    '.jpg': 'image/jpeg', '.jpeg': 'image/jpeg',
    '.png': 'image/png', '.webp': 'image/webp',
    '.gif': 'image/gif', '.bmp': 'image/bmp',
}


def natural_sort_key(s: str):
    return [int(c) if c.isdigit() else c.lower() for c in re.split(r'(\d+)', str(s))]


def get_images(folder: Path) -> list[Path]:
    imgs = [f for f in folder.iterdir() if f.is_file() and f.suffix.lower() in IMAGE_EXTS]
    imgs.sort(key=lambda p: natural_sort_key(p.name))
    return imgs


def get_image_size(filepath: Path) -> tuple[int, int]:
    """Read image dimensions without Pillow if possible, fallback to Pillow."""
    ext = filepath.suffix.lower()
    try:
        with open(filepath, 'rb') as f:
            data = f.read(4096)

        # PNG
        if ext == '.png' and data[:8] == b'\x89PNG\r\n\x1a\n':
            w = struct.unpack('>I', data[16:20])[0]
            h = struct.unpack('>I', data[20:24])[0]
            return w, h

        # GIF
        if ext == '.gif' and data[:3] in (b'GIF',):
            w = struct.unpack('<H', data[6:8])[0]
            h = struct.unpack('<H', data[8:10])[0]
            return w, h

        # BMP
        if ext == '.bmp' and data[:2] == b'BM':
            w = abs(struct.unpack('<i', data[18:22])[0])
            h = abs(struct.unpack('<i', data[22:26])[0])
            return w, h

        # JPEG
        if ext in ('.jpg', '.jpeg') and data[:2] == b'\xff\xd8':
            offset = 2
            while offset < len(data) - 8:
                if data[offset] != 0xFF:
                    break
                marker = data[offset + 1]
                if marker in range(0xC0, 0xD0) and marker not in (0xC4, 0xC8, 0xCC):
                    h = struct.unpack('>H', data[offset+5:offset+7])[0]
                    w = struct.unpack('>H', data[offset+7:offset+9])[0]
                    return w, h
                seg_len = struct.unpack('>H', data[offset+2:offset+4])[0]
                offset += 2 + seg_len
    except Exception:
        pass

    # Fallback: use Pillow
    try:
        from PIL import Image
        with Image.open(filepath) as im:
            return im.size
    except Exception:
        return 800, 1200


def get_image_size_from_bytes(data: bytes, ext: str) -> tuple[int, int]:
    """Read image dimensions from raw bytes."""
    try:
        if ext == '.png' and data[:8] == b'\x89PNG\r\n\x1a\n':
            return struct.unpack('>I', data[16:20])[0], struct.unpack('>I', data[20:24])[0]
        if ext == '.gif' and data[:3] == b'GIF':
            return struct.unpack('<H', data[6:8])[0], struct.unpack('<H', data[8:10])[0]
        if ext == '.bmp' and data[:2] == b'BM':
            return abs(struct.unpack('<i', data[18:22])[0]), abs(struct.unpack('<i', data[22:26])[0])
        if ext in ('.jpg', '.jpeg') and data[:2] == b'\xff\xd8':
            offset = 2
            while offset < min(len(data), 65536) - 8:
                if data[offset] != 0xFF:
                    break
                marker = data[offset + 1]
                if marker in range(0xC0, 0xD0) and marker not in (0xC4, 0xC8, 0xCC):
                    h = struct.unpack('>H', data[offset+5:offset+7])[0]
                    w = struct.unpack('>H', data[offset+7:offset+9])[0]
                    return w, h
                seg_len = struct.unpack('>H', data[offset+2:offset+4])[0]
                offset += 2 + seg_len
    except Exception:
        pass
    try:
        import io
        from PIL import Image
        with Image.open(io.BytesIO(data)) as im:
            return im.size
    except Exception:
        return 800, 1200


def _escape_xml(s: str) -> str:
    return s.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;').replace('"', '&quot;')


def build_epub_from_folder(
    folder: Path,
    output: Path,
    title: str = '',
    author: str = '',
    direction: str = 'rtl',
    on_progress=None,
) -> int:
    """
    Build EPUB from a folder of images.
    Returns number of pages, or 0 if skipped.
    """
    images = get_images(folder)
    if not images:
        return 0

    if not title:
        title = folder.name

    book_id = str(uuid.uuid4())
    vp_w, vp_h = get_image_size(images[0])

    with zipfile.ZipFile(output, 'w', zipfile.ZIP_STORED) as zf:
        zf.writestr('mimetype', 'application/epub+zip')
        zf.writestr('META-INF/container.xml',
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">\n'
            '  <rootfiles>\n'
            '    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>\n'
            '  </rootfiles>\n'
            '</container>\n'
        )

        manifest_items = []
        spine_items = []

        for i, img_path in enumerate(images):
            idx = f"{i:04d}"
            ext = img_path.suffix.lower()
            media_type = MEDIA_TYPES.get(ext, 'image/jpeg')
            img_filename = f"img_{idx}{ext}"
            xhtml_filename = f"page_{idx}.xhtml"

            zf.write(img_path, f"OEBPS/images/{img_filename}")

            w, h = get_image_size(img_path)

            xhtml = (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<!DOCTYPE html>\n'
                '<html xmlns="http://www.w3.org/1999/xhtml">\n'
                '<head>\n'
                f'  <meta name="viewport" content="width={w}, height={h}"/>\n'
                f'  <title>Page {i+1}</title>\n'
                '  <style>\n'
                '    html, body { margin:0; padding:0; width:100%; height:100%; }\n'
                '    img { width:100%; height:100%; object-fit:contain; display:block; }\n'
                '  </style>\n'
                '</head>\n'
                '<body>\n'
                f'  <img src="images/{img_filename}" alt="page {i+1}"/>\n'
                '</body>\n'
                '</html>\n'
            )
            zf.writestr(f"OEBPS/{xhtml_filename}", xhtml)

            manifest_items.append(
                f'    <item id="img_{idx}" href="images/{img_filename}" media-type="{media_type}"/>'
            )
            manifest_items.append(
                f'    <item id="page_{idx}" href="{xhtml_filename}" media-type="application/xhtml+xml"/>'
            )
            spine_items.append(f'    <itemref idref="page_{idx}"/>')

            if on_progress and (i % 5 == 0 or i == len(images) - 1):
                on_progress(i + 1, len(images), title)

        now = datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
        opf = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid"\n'
            '         prefix="rendition: http://www.idpf.org/vocab/rendition/#">\n'
            '  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
            f'    <dc:identifier id="uid">urn:uuid:{book_id}</dc:identifier>\n'
            f'    <dc:title>{_escape_xml(title)}</dc:title>\n'
            + (f'    <dc:creator>{_escape_xml(author)}</dc:creator>\n' if author else '')
            + '    <dc:language>zh</dc:language>\n'
            f'    <meta property="dcterms:modified">{now}</meta>\n'
            '    <meta property="rendition:layout">pre-paginated</meta>\n'
            '    <meta property="rendition:spread">landscape</meta>\n'
            '    <meta property="rendition:orientation">auto</meta>\n'
            f'    <meta name="fixed-layout" content="true"/>\n'
            f'    <meta name="original-resolution" content="{vp_w}x{vp_h}"/>\n'
            '  </metadata>\n'
            '  <manifest>\n'
            '    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>\n'
            + '\n'.join(manifest_items) + '\n'
            '  </manifest>\n'
            f'  <spine page-progression-direction="{direction}">\n'
            + '\n'.join(spine_items) + '\n'
            '  </spine>\n'
            '</package>\n'
        )
        zf.writestr('OEBPS/content.opf', opf)

        nav = (
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<!DOCTYPE html>\n'
            '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">\n'
            '<head><title>Navigation</title></head>\n'
            '<body>\n'
            '  <nav epub:type="toc" id="toc">\n'
            '    <ol>\n'
            '      <li><a href="page_0000.xhtml">Cover</a></li>\n'
            '    </ol>\n'
            '  </nav>\n'
            '</body>\n'
            '</html>\n'
        )
        zf.writestr('OEBPS/nav.xhtml', nav)

    return len(images)


def build_epub_from_zip(
    zip_path: Path,
    output: Path,
    title: str = '',
    author: str = '',
    direction: str = 'rtl',
    on_progress=None,
) -> int:
    """Build EPUB from a ZIP archive of images. Returns page count."""
    with zipfile.ZipFile(zip_path, 'r') as src_zip:
        entries = []
        for info in src_zip.infolist():
            if info.is_dir():
                continue
            name = os.path.basename(info.filename)
            ext = os.path.splitext(name)[1].lower()
            if ext not in IMAGE_EXTS:
                continue
            if '__MACOSX' in info.filename or name.startswith('.'):
                continue
            entries.append((info.filename, name, ext))

        entries.sort(key=lambda e: natural_sort_key(e[0]))
        if not entries:
            return 0

        if not title:
            title = zip_path.stem

        book_id = str(uuid.uuid4())
        first_data = src_zip.read(entries[0][0])
        vp_w, vp_h = get_image_size_from_bytes(first_data, entries[0][2])

        with zipfile.ZipFile(output, 'w', zipfile.ZIP_STORED) as zf:
            zf.writestr('mimetype', 'application/epub+zip')
            zf.writestr('META-INF/container.xml',
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">\n'
                '  <rootfiles>\n'
                '    <rootfile full-path="OEBPS/content.opf" media-type="application/oebps-package+xml"/>\n'
                '  </rootfiles>\n'
                '</container>\n'
            )

            manifest_items = []
            spine_items = []

            for i, (src_path, name, ext) in enumerate(entries):
                idx = f"{i:04d}"
                media_type = MEDIA_TYPES.get(ext, 'image/jpeg')
                img_filename = f"img_{idx}{ext}"
                xhtml_filename = f"page_{idx}.xhtml"

                img_data = src_zip.read(src_path)
                zf.writestr(f"OEBPS/images/{img_filename}", img_data)

                w, h = get_image_size_from_bytes(img_data, ext)

                xhtml = (
                    '<?xml version="1.0" encoding="UTF-8"?>\n'
                    '<!DOCTYPE html>\n'
                    '<html xmlns="http://www.w3.org/1999/xhtml">\n'
                    '<head>\n'
                    f'  <meta name="viewport" content="width={w}, height={h}"/>\n'
                    f'  <title>Page {i+1}</title>\n'
                    '  <style>\n'
                    '    html, body { margin:0; padding:0; width:100%; height:100%; }\n'
                    '    img { width:100%; height:100%; object-fit:contain; display:block; }\n'
                    '  </style>\n'
                    '</head>\n'
                    '<body>\n'
                    f'  <img src="images/{img_filename}" alt="page {i+1}"/>\n'
                    '</body>\n'
                    '</html>\n'
                )
                zf.writestr(f"OEBPS/{xhtml_filename}", xhtml)

                manifest_items.append(
                    f'    <item id="img_{idx}" href="images/{img_filename}" media-type="{media_type}"/>'
                )
                manifest_items.append(
                    f'    <item id="page_{idx}" href="{xhtml_filename}" media-type="application/xhtml+xml"/>'
                )
                spine_items.append(f'    <itemref idref="page_{idx}"/>')

                if on_progress and (i % 5 == 0 or i == len(entries) - 1):
                    on_progress(i + 1, len(entries), title)

            now = datetime.utcnow().strftime('%Y-%m-%dT%H:%M:%SZ')
            opf = (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="uid"\n'
                '         prefix="rendition: http://www.idpf.org/vocab/rendition/#">\n'
                '  <metadata xmlns:dc="http://purl.org/dc/elements/1.1/">\n'
                f'    <dc:identifier id="uid">urn:uuid:{book_id}</dc:identifier>\n'
                f'    <dc:title>{_escape_xml(title)}</dc:title>\n'
                + (f'    <dc:creator>{_escape_xml(author)}</dc:creator>\n' if author else '')
                + '    <dc:language>zh</dc:language>\n'
                f'    <meta property="dcterms:modified">{now}</meta>\n'
                '    <meta property="rendition:layout">pre-paginated</meta>\n'
                '    <meta property="rendition:spread">landscape</meta>\n'
                '    <meta property="rendition:orientation">auto</meta>\n'
                f'    <meta name="fixed-layout" content="true"/>\n'
                f'    <meta name="original-resolution" content="{vp_w}x{vp_h}"/>\n'
                '  </metadata>\n'
                '  <manifest>\n'
                '    <item id="nav" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>\n'
                + '\n'.join(manifest_items) + '\n'
                '  </manifest>\n'
                f'  <spine page-progression-direction="{direction}">\n'
                + '\n'.join(spine_items) + '\n'
                '  </spine>\n'
                '</package>\n'
            )
            zf.writestr('OEBPS/content.opf', opf)

            nav = (
                '<?xml version="1.0" encoding="UTF-8"?>\n'
                '<!DOCTYPE html>\n'
                '<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops">\n'
                '<head><title>Navigation</title></head>\n'
                '<body>\n'
                '  <nav epub:type="toc" id="toc">\n'
                '    <ol>\n'
                '      <li><a href="page_0000.xhtml">Cover</a></li>\n'
                '    </ol>\n'
                '  </nav>\n'
                '</body>\n'
                '</html>\n'
            )
            zf.writestr('OEBPS/nav.xhtml', nav)

    return len(entries)
