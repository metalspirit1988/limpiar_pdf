import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import threading
import os
import re
import fitz  # PyMuPDF


class LimpiadorPDFApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Limpiador de Marca de Agua - DOSPRN")
        self.root.geometry("460x240")
        self.root.resizable(False, False)

        # Estilo general
        frame = tk.Frame(root, padx=20, pady=20)
        frame.pack(expand=True, fill="both")

        lbl_titulo = tk.Label(
            frame,
            text="Eliminar Marca de Agua (DOSPRN UNREGISTERED)",
            font=("Segoe UI", 11, "bold")
        )
        lbl_titulo.pack(pady=(0, 5))

        lbl_sub = tk.Label(
            frame,
            text="Mantiene intacto el formato, tablas y fuentes del PDF.",
            font=("Segoe UI", 9),
            fg="#555555"
        )
        lbl_sub.pack(pady=(0, 15))

        self.btn_seleccionar = tk.Button(
            frame,
            text="Seleccionar PDF y Limpiar...",
            font=("Segoe UI", 10, "bold"),
            bg="#0066cc",
            fg="white",
            activebackground="#0052a3",
            activeforeground="white",
            cursor="hand2",
            padx=15,
            pady=8,
            borderwidth=0,
            command=self.iniciar_proceso
        )
        self.btn_seleccionar.pack(pady=(0, 15))

        self.progress = ttk.Progressbar(frame, orient="horizontal", length=380, mode="determinate")
        self.progress.pack(pady=(0, 8))

        self.lbl_estado = tk.Label(frame, text="Esperando archivo...", font=("Segoe UI", 9), fg="#333333")
        self.lbl_estado.pack()

    def iniciar_proceso(self):
        ruta_entrada = filedialog.askopenfilename(
            title="Selecciona el PDF con marca de agua",
            filetypes=[("Archivos PDF", "*.pdf")]
        )
        if not ruta_entrada:
            return

        nombre_base = os.path.splitext(os.path.basename(ruta_entrada))[0]
        ruta_salida = filedialog.asksaveasfilename(
            title="Guardar PDF limpio como...",
            initialfile=f"{nombre_base}_SIN_MARCA.pdf",
            defaultextension=".pdf",
            filetypes=[("Archivos PDF", "*.pdf")]
        )
        if not ruta_salida:
            return

        self.btn_seleccionar.config(state="disabled")
        self.progress["value"] = 0
        self.lbl_estado.config(text="Procesando páginas...")

        hilo = threading.Thread(target=self.procesar_pdf, args=(ruta_entrada, ruta_salida), daemon=True)
        hilo.start()

    def limpiar_stream(self, stream_bytes):
        texto = stream_bytes.decode("latin-1")

        # 1. Elimina SOLO el bloque BT...ET individual con color gris antes de BT (sin cruzar a otros BT)
        texto = re.sub(
            r"(?:0?\.\d+\s+0?\.\d+\s+0?\.\d+\s+rg|0?\.\d+\s+g)\s*BT(?:(?!BT).)*?ET",
            "",
            texto,
            flags=re.DOTALL
        )

        # 2. Respaldo seguro: elimina SOLO el bloque BT...ET individual con fuente gigante (>= 25 pt)
        texto = re.sub(
            r"BT(?:(?!BT).)*?/R\d+\s+(?:[2-9]\d|\d{3,})(?:\.\d+)?\s+Tf(?:(?!BT).)*?ET",
            "",
            texto,
            flags=re.DOTALL
        )

        return texto.encode("latin-1")

    def procesar_pdf(self, ruta_entrada, ruta_salida):
        try:
            doc = fitz.open(ruta_entrada)
            total_paginas = len(doc)
            xrefs_limpios = set()

            for i, page in enumerate(doc):
                page.clean_contents()

                # Limpia el flujo principal de la página
                for xref in page.get_contents():
                    if xref not in xrefs_limpios:
                        doc.update_stream(xref, self.limpiar_stream(doc.xref_stream(xref)))
                        xrefs_limpios.add(xref)

                # Limpia también si la marca está dentro de un contenedor XObject
                for xobj in page.get_xobjects():
                    xref = xobj[0]
                    if xref not in xrefs_limpios and doc.xref_is_stream(xref):
                        doc.update_stream(xref, self.limpiar_stream(doc.xref_stream(xref)))
                        xrefs_limpios.add(xref)

                if i % 5 == 0 or i == total_paginas - 1:
                    porcentaje = ((i + 1) / total_paginas) * 100
                    self.root.after(0, self.actualizar_ui, porcentaje, f"Procesando página {i + 1} de {total_paginas}...")

            self.root.after(0, self.actualizar_ui, 100, "Guardando archivo optimizado...")
            doc.save(ruta_salida, garbage=4, deflate=True)
            doc.close()

            self.root.after(0, self.finalizar_exito, ruta_salida)

        except Exception as e:
            self.root.after(0, self.finalizar_error, str(e))

    def actualizar_ui(self, porcentaje, texto):
        self.progress["value"] = porcentaje
        self.lbl_estado.config(text=texto)

    def finalizar_exito(self, ruta_salida):
        self.btn_seleccionar.config(state="normal")
        self.lbl_estado.config(text="¡Proceso completado con éxito!")
        messagebox.showinfo("Listo", f"Marca de agua eliminada correctamente.\n\nGuardado en:\n{ruta_salida}")

    def finalizar_error(self, error_msg):
        self.btn_seleccionar.config(state="normal")
        self.lbl_estado.config(text="Ocurrió un error.")
        messagebox.showerror("Error", f"No se pudo procesar el PDF:\n{error_msg}")


if __name__ == "__main__":
    root = tk.Tk()
    app = LimpiadorPDFApp(root)
    root.mainloop()