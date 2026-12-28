import sys
import os
import zlib
import json
import pikepdf
from PyQt5.QtWidgets import (
    QApplication, QMainWindow, QFileDialog,
    QPushButton, QLabel, QVBoxLayout, QWidget,
    QListWidget, QMessageBox
)

STEGO_SIGNATURE = "STEGO_PDF_V1"


class PDFStego:
    def __init__(self, pdf_path):
        self.pdf_path = pdf_path
        self.pdf = pikepdf.open(pdf_path, allow_overwriting_input=True)

    def _registry(self):
        root = self.pdf.Root
        names = root.get("/Names")
        if names is None:
            names = pikepdf.Dictionary()
            root["/Names"] = names
        stego = names.get("/Stego")
        if stego is None:
            stego = pikepdf.Array()
            names["/Stego"] = stego
        return stego

    def _serialize_payload(self, meta, blob):
        header = json.dumps(meta, separators=(",", ":")).encode()
        return b"\n".join([STEGO_SIGNATURE.encode(), header, blob])

    def _parse_stream(self, obj):
        try:
            data = obj.read_bytes()
            if not data.startswith(STEGO_SIGNATURE.encode()):
                return None
            parts = data.split(b"\n", 2)
            if len(parts) < 3:
                return None
            _, header, blob = parts
            meta = json.loads(header.decode())
            meta["blob"] = blob
            return meta
        except Exception:
            return None

    def _get_stego_records(self):
        records = []
        for obj in self._registry():
            if not isinstance(obj, pikepdf.Stream):
                continue
            parsed = self._parse_stream(obj)
            if parsed:
                records.append((obj, parsed))
        return records

    def embed_file(self, filepath):
        with open(filepath, "rb") as f:
            raw = f.read()

        compressed = zlib.compress(raw)

        payload_meta = {
            "signature": STEGO_SIGNATURE,
            "filename": os.path.basename(filepath),
            "size": len(raw),
            "deleted": False
        }

        stream = pikepdf.Stream(self.pdf, self._serialize_payload(payload_meta, compressed))
        self._registry().append(stream)

    def list_files(self):
        files = []
        for _, meta in self._get_stego_records():
            meta_copy = {k: v for k, v in meta.items() if k != "blob"}
            files.append(meta_copy)
        return files

    def extract_file(self, filename, out_dir):
        for _, meta in self._get_stego_records():
            if meta["filename"] == filename and not meta["deleted"]:
                raw = zlib.decompress(meta["blob"])
                with open(os.path.join(out_dir, filename), "wb") as f:
                    f.write(raw)
                return True
        return False

    def delete_file(self, filename):
        for obj, meta in self._get_stego_records():
            if meta["filename"] == filename:
                meta["deleted"] = True
                obj.write(self._serialize_payload({k: v for k, v in meta.items() if k != "blob"}, meta["blob"]))

    def save(self, out_path):
        incremental = out_path == self.pdf_path
        try:
            self.pdf.save(out_path, incremental=incremental)
        except TypeError:
            # Fallback for pikepdf versions without the incremental parameter
            self.pdf.save(out_path)


class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("PDF Steganography Tool")
        self.setGeometry(300, 200, 500, 400)

        self.pdf_stego = None

        self.label = QLabel("No PDF loaded")
        self.list_widget = QListWidget()

        btn_load = QPushButton("Load PDF")
        btn_hide = QPushButton("Hide File")
        btn_extract = QPushButton("Extract File")
        btn_delete = QPushButton("Delete File")
        btn_save = QPushButton("Save PDF")

        btn_load.clicked.connect(self.load_pdf)
        btn_hide.clicked.connect(self.hide_file)
        btn_extract.clicked.connect(self.extract_file)
        btn_delete.clicked.connect(self.delete_file)
        btn_save.clicked.connect(self.save_pdf)

        layout = QVBoxLayout()
        layout.addWidget(self.label)
        layout.addWidget(btn_load)
        layout.addWidget(self.list_widget)
        layout.addWidget(btn_hide)
        layout.addWidget(btn_extract)
        layout.addWidget(btn_delete)
        layout.addWidget(btn_save)

        container = QWidget()
        container.setLayout(layout)
        self.setCentralWidget(container)

    def load_pdf(self):
        path, _ = QFileDialog.getOpenFileName(self, "Open PDF", "", "PDF Files (*.pdf)")
        if path:
            self.pdf_stego = PDFStego(path)
            self.label.setText(path)
            self.refresh_list()

    def refresh_list(self):
        self.list_widget.clear()
        if not self.pdf_stego:
            return
        for f in self.pdf_stego.list_files():
            status = "DELETED" if f["deleted"] else "ACTIVE"
            self.list_widget.addItem(f"{f['filename']} ({status})")

    def hide_file(self):
        if not self.pdf_stego:
            return
        path, _ = QFileDialog.getOpenFileName(self, "Select File")
        if path:
            self.pdf_stego.embed_file(path)
            self.refresh_list()

    def extract_file(self):
        item = self.list_widget.currentItem()
        if not item:
            return
        # Extract filename safely even when it contains spaces
        try:
            filename = item.text().rsplit(" (", 1)[0]
        except Exception:
            filename = item.text()
        out_dir = QFileDialog.getExistingDirectory(self, "Select Output Directory")
        if not out_dir:
            return
        if self.pdf_stego.extract_file(filename, out_dir):
            QMessageBox.information(self, "OK", "File extracted")
        else:
            QMessageBox.warning(self, "Not found", "Could not extract the selected file. It may be marked deleted or missing.")

    def delete_file(self):
        item = self.list_widget.currentItem()
        if not item:
            return
        try:
            filename = item.text().rsplit(" (", 1)[0]
        except Exception:
            filename = item.text()
        self.pdf_stego.delete_file(filename)
        self.refresh_list()

    def save_pdf(self):
        path, _ = QFileDialog.getSaveFileName(self, "Save PDF", "", "PDF Files (*.pdf)")
        if path:
            self.pdf_stego.save(path)
            QMessageBox.information(self, "Saved", "PDF saved successfully")


if __name__ == "__main__":
    app = QApplication(sys.argv)
    window = MainWindow()
    window.show()
    sys.exit(app.exec_())
