"""
app.py
الواجهة الرسومية لتطبيق StudyHelper باستخدام CustomTkinter.
تتيح اختيار ملف PDF أو إدخال النص مباشرة، وضبط عدد الأسئلة،
وعرض الملخص والأسئلة، وتصديرها إلى TXT أو MD أو PDF.
"""

from pathlib import Path
import threading
import tkinter as tk
from tkinter import filedialog, messagebox
import customtkinter as ctk

from extractor import prepare_source_text
from ai_processor import generate_study_package
from exporter import export_to_txt, export_to_markdown, export_to_pdf


ctk.set_appearance_mode("System")
ctk.set_default_color_theme("blue")


class StudyHelperApp(ctk.CTk):
    """النافذة الرئيسية لتطبيق StudyHelper."""

    def __init__(self) -> None:
        super().__init__()
        self.title("StudyHelper — مساعد المذاكرة وتوليد الأسئلة")
        self.geometry("1120x760")
        self.minsize(920, 620)

        self.selected_pdf_path: str | None = None
        self.generated_output: str = ""

        self._build_layout()

    def _build_layout(self) -> None:
        """يبني العناصر الرسومية للواجهة."""
        self.grid_columnconfigure(0, weight=5)
        self.grid_columnconfigure(1, weight=6)
        self.grid_rowconfigure(1, weight=1)

        # الشريط العلوي
        header_frame = ctk.CTkFrame(self, corner_radius=10)
        header_frame.grid(row=0, column=0, columnspan=2, padx=14, pady=(14, 8), sticky="ew")
        header_frame.grid_columnconfigure(0, weight=1)

        title_label = ctk.CTkLabel(
            header_frame,
            text="StudyHelper — تحويل المحاضرات إلى ملخصات وأسئلة تدريبية",
            font=ctk.CTkFont(size=20, weight="bold"),
        )
        title_label.grid(row=0, column=0, padx=16, pady=(10, 2), sticky="w")

        self.status_label = ctk.CTkLabel(
            header_frame,
            text="جاهز: اختر ملف PDF أو اكتب نص المحاضرة للبدء.",
            font=ctk.CTkFont(size=13),
        )
        self.status_label.grid(row=1, column=0, padx=16, pady=(0, 10), sticky="w")

        # العمود الأيسر: مصدر النص وإعدادات التوليد
        left_panel = ctk.CTkFrame(self, corner_radius=10)
        left_panel.grid(row=1, column=0, padx=(14, 7), pady=(4, 14), sticky="nsew")
        left_panel.grid_columnconfigure(0, weight=1)
        left_panel.grid_rowconfigure(3, weight=1)

        pdf_row = ctk.CTkFrame(left_panel, fg_color="transparent")
        pdf_row.grid(row=0, column=0, padx=12, pady=(12, 6), sticky="ew")
        pdf_row.grid_columnconfigure(1, weight=1)

        self.select_pdf_btn = ctk.CTkButton(
            pdf_row,
            text="اختيار ملف PDF",
            width=130,
            command=self._choose_pdf,
        )
        self.select_pdf_btn.grid(row=0, column=0, padx=(0, 8))

        self.pdf_path_label = ctk.CTkLabel(
            pdf_row,
            text="لم يتم اختيار ملف PDF",
            anchor="w",
        )
        self.pdf_path_label.grid(row=0, column=1, sticky="ew")

        self.clear_pdf_btn = ctk.CTkButton(
            pdf_row,
            text="إزالة",
            width=65,
            fg_color="#6c757d",
            hover_color="#5a6268",
            command=self._clear_pdf,
        )
        self.clear_pdf_btn.grid(row=0, column=2, padx=(6, 0))

        ctk.CTkLabel(
            left_panel,
            text="أو أدخل / الصق نص المحاضرة مباشرة:",
            font=ctk.CTkFont(size=13, weight="bold"),
        ).grid(row=1, column=0, padx=14, pady=(6, 4), sticky="w")

        self.input_textbox = ctk.CTkTextbox(left_panel, wrap="word", font=ctk.CTkFont(size=13))
        self.input_textbox.grid(row=3, column=0, padx=12, pady=(0, 10), sticky="nsew")

        # إعدادات الأسئلة واللغة
        settings_frame = ctk.CTkFrame(left_panel)
        settings_frame.grid(row=4, column=0, padx=12, pady=(0, 12), sticky="ew")
        settings_frame.grid_columnconfigure((0, 1, 2), weight=1)

        ctk.CTkLabel(settings_frame, text="عدد أسئلة MCQ:").grid(row=0, column=0, padx=8, pady=(8, 2))
        self.mcq_slider = ctk.CTkSlider(settings_frame, from_=2, to=12, number_of_steps=10)
        self.mcq_slider.set(5)
        self.mcq_slider.grid(row=1, column=0, padx=8, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(settings_frame, text="عدد صح وخطأ:").grid(row=0, column=1, padx=8, pady=(8, 2))
        self.tf_slider = ctk.CTkSlider(settings_frame, from_=2, to=12, number_of_steps=10)
        self.tf_slider.set(5)
        self.tf_slider.grid(row=1, column=1, padx=8, pady=(0, 8), sticky="ew")

        ctk.CTkLabel(settings_frame, text="لغة المخرجات:").grid(row=0, column=2, padx=8, pady=(8, 2))
        self.lang_menu = ctk.CTkOptionMenu(
            settings_frame,
            values=["تلقائي (حسب لغة النص)", "العربية", "English"],
        )
        self.lang_menu.set("تلقائي (حسب لغة النص)")
        self.lang_menu.grid(row=1, column=2, padx=8, pady=(0, 8), sticky="ew")

        self.generate_btn = ctk.CTkButton(
            left_panel,
            text="توليد الملخص والأسئلة التدريبية",
            height=40,
            font=ctk.CTkFont(size=15, weight="bold"),
            command=self._start_generation_thread,
        )
        self.generate_btn.grid(row=5, column=0, padx=12, pady=(0, 12), sticky="ew")

        # العمود الأيمن: عرض المخرجات والتصدير
        right_panel = ctk.CTkFrame(self, corner_radius=10)
        right_panel.grid(row=1, column=1, padx=(7, 14), pady=(4, 14), sticky="nsew")
        right_panel.grid_columnconfigure(0, weight=1)
        right_panel.grid_rowconfigure(1, weight=1)

        ctk.CTkLabel(
            right_panel,
            text="الملخص المنظم والأسئلة التدريبية:",
            font=ctk.CTkFont(size=14, weight="bold"),
        ).grid(row=0, column=0, padx=14, pady=(12, 6), sticky="w")

        self.output_textbox = ctk.CTkTextbox(right_panel, wrap="word", font=ctk.CTkFont(size=13))
        self.output_textbox.grid(row=1, column=0, padx=12, pady=(0, 10), sticky="nsew")

        export_frame = ctk.CTkFrame(right_panel)
        export_frame.grid(row=2, column=0, padx=12, pady=(0, 12), sticky="ew")
        export_frame.grid_columnconfigure((0, 1, 2), weight=1)

        ctk.CTkButton(
            export_frame,
            text="تصدير TXT",
            command=lambda: self._export_result("txt"),
        ).grid(row=0, column=0, padx=6, pady=10, sticky="ew")

        ctk.CTkButton(
            export_frame,
            text="تصدير Markdown (.md)",
            command=lambda: self._export_result("md"),
        ).grid(row=0, column=1, padx=6, pady=10, sticky="ew")

        ctk.CTkButton(
            export_frame,
            text="تصدير PDF",
            command=lambda: self._export_result("pdf"),
        ).grid(row=0, column=2, padx=6, pady=10, sticky="ew")

    def _choose_pdf(self) -> None:
        file_path = filedialog.askopenfilename(
            title="اختر ملف PDF",
            filetypes=[("PDF Files", "*.pdf")],
        )
        if file_path:
            self.selected_pdf_path = file_path
            self.pdf_path_label.configure(text=Path(file_path).name)

    def _clear_pdf(self) -> None:
        self.selected_pdf_path = None
        self.pdf_path_label.configure(text="لم يتم اختيار ملف PDF")

    def _set_busy(self, busy: bool, status_text: str) -> None:
        state = "disabled" if busy else "normal"
        self.generate_btn.configure(state=state)
        self.select_pdf_btn.configure(state=state)
        self.status_label.configure(text=status_text)

    def _start_generation_thread(self) -> None:
        direct_text = self.input_textbox.get("1.0", tk.END).strip()
        pdf_path = self.selected_pdf_path
        num_mcq = int(self.mcq_slider.get())
        num_tf = int(self.tf_slider.get())
        lang_mode = self.lang_menu.get()

        self._set_busy(True, "جاري استخراج النص وتوليد الملخص والأسئلة...")

        def worker() -> None:
            try:
                source_text, meta = prepare_source_text(direct_text=direct_text, pdf_path=pdf_path)
                result = generate_study_package(
                    source_text=source_text,
                    num_mcq=num_mcq,
                    num_tf=num_tf,
                    language_mode=lang_mode,
                )
                empty_warn = ""
                if meta.get("empty_pages"):
                    empty_warn = f" (تنبيه: صفحات فارغة/صور: {meta['empty_pages']})"

                self.after(0, self._on_generation_success, result, empty_warn)
            except Exception as exc:
                self.after(0, self._on_generation_error, str(exc))

        threading.Thread(target=worker, daemon=True).start()

    def _on_generation_success(self, result: str, warning_suffix: str) -> None:
        self.generated_output = result
        self.output_textbox.delete("1.0", tk.END)
        self.output_textbox.insert("1.0", result)
        self._set_busy(False, f"تم التوليد بنجاح.{warning_suffix}")

    def _on_generation_error(self, error_message: str) -> None:
        self._set_busy(False, "حدث خطأ أثناء المعالجة.")
        messagebox.showerror("خطأ", error_message)

    def _export_result(self, fmt: str) -> None:
        current_text = self.output_textbox.get("1.0", tk.END).strip()
        if not current_text:
            messagebox.showwarning("تنبيه", "لا يوجد ملخص أو أسئلة لتصديرها بعد.")
            return

        ext_map = {
            "txt": ("Text Files", "*.txt", ".txt"),
            "md": ("Markdown Files", "*.md", ".md"),
            "pdf": ("PDF Files", "*.pdf", ".pdf"),
        }
        label, pattern, default_ext = ext_map[fmt]

        save_path = filedialog.asksaveasfilename(
            title="حفظ الملف",
            defaultextension=default_ext,
            filetypes=[(label, pattern)],
        )
        if not save_path:
            return

        try:
            if fmt == "txt":
                out_file = export_to_txt(current_text, save_path)
            elif fmt == "md":
                out_file = export_to_markdown(current_text, save_path)
            else:
                out_file = export_to_pdf(current_text, save_path)

            self.status_label.configure(text=f"تم التصدير إلى: {out_file}")
            messagebox.showinfo("تم الحفظ", f"تم تصدير الملف بنجاح:\n{out_file}")
        except Exception as exc:
            messagebox.showerror("خطأ في التصدير", f"تعذر تصدير الملف:\n{exc}")


if __name__ == "__main__":
    app = StudyHelperApp()
    app.mainloop()