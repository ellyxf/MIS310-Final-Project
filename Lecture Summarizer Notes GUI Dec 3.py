# Lecture-to-Notes Summarizer

import tkinter as tk
from tkinter import messagebox
from tkinter import filedialog
import pymupdf
from google import genai
from google.genai import types

GEMINI_API_KEY = "TEMP"

main_window = tk.Tk()
main_window.title('Lecture-to-Notes Summarizer')
main_window.geometry('1000x730')
main_window.resizable(0, 0)

input_method = tk.StringVar()
input_method.set('Paste Transcript')

note_length = tk.StringVar()
note_length.set('Standard')

include_terms = tk.BooleanVar(value=False)

# Stores image bytes if an infographic/image file is selected
uploaded_image_bytes = None
uploaded_image_mime = None

IMAGE_EXTENSIONS = ('.png', '.jpg', '.jpeg', '.webp')


def get_mime_type(path):
    lower = path.lower()
    if lower.endswith('.png'):
        return 'image/png'
    if lower.endswith('.jpg') or lower.endswith('.jpeg'):
        return 'image/jpeg'
    if lower.endswith('.webp'):
        return 'image/webp'
    return 'image/png'


def browse_pdf():
    global uploaded_image_bytes, uploaded_image_mime

    file_path = filedialog.askopenfilename(
        title='Select PDF or Infographic Image',
        filetypes=[
            ('PDF and Image files', '*.pdf *.png *.jpg *.jpeg *.webp'),
            ('PDF files', '*.pdf'),
            ('Image files', '*.png *.jpg *.jpeg *.webp'),
            ('All Files', '*.*')
        ]
    )

    if file_path:
        filename = file_path.split('/')[-1].split('\\')[-1]
        pdf_name_label.config(text=filename)
        input_method.set('Upload PDF')
        uploaded_image_bytes = None
        uploaded_image_mime = None

        try:
            if file_path.lower().endswith('.pdf'):
                doc = pymupdf.open(file_path)
                extracted_text = ""
                for page in doc:
                    extracted_text += page.get_text()

                lecture_text.delete('1.0', tk.END)
                if extracted_text.strip():
                    lecture_text.insert('1.0', extracted_text)
                    status_label.config(text=f'Status: Loaded {filename} successfully!', fg='green')
                else:
                    # Fallback for image-only/infographic PDFs: render first few pages for Gemini vision
                    pages_to_render = min(len(doc), 5)
                    images_parts = []
                    for i in range(pages_to_render):
                        pix = doc[i].get_pixmap(dpi=150)
                        images_parts.append(types.Part.from_bytes(data=pix.tobytes('png'), mime_type='image/png'))
                    uploaded_image_bytes = images_parts
                    uploaded_image_mime = 'multi_pdf_pages'
                    lecture_text.insert('1.0', f'[Image-based PDF detected: {filename} ({pages_to_render} page(s) queued for visual reading)]')
                    status_label.config(text=f'Status: Loaded visual PDF {filename} for AI reading!', fg='green')

            elif file_path.lower().endswith(IMAGE_EXTENSIONS):
                with open(file_path, 'rb') as f:
                    uploaded_image_bytes = f.read()
                uploaded_image_mime = get_mime_type(file_path)

                lecture_text.delete('1.0', tk.END)
                lecture_text.insert('1.0', f'[Infographic / Image attached: {filename}]')
                status_label.config(text=f'Status: Loaded image {filename} successfully!', fg='green')

            else:
                with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                    content = f.read()
                lecture_text.delete('1.0', tk.END)
                lecture_text.insert('1.0', content)
                status_label.config(text=f'Status: Loaded {filename} successfully!', fg='green')

        except Exception as e:
            messagebox.showerror('File Error', f'Could not read file: {e}')
            status_label.config(text='Status: Failed to load file', fg='red')


def generate_notes():
    lecture = lecture_text.get('1.0', tk.END).strip()
    title = title_entry.get().strip()

    has_image = uploaded_image_bytes is not None

    if lecture == '' and not has_image:
        messagebox.showerror('Missing lecture', 'Please paste or upload your lecture text or infographic')
        status_label.config(text='Status: No lecture text entered', fg='red')
        return

    if title == '':
        title = 'Lecture Notes'

    length = note_length.get()
    terms_wanted = include_terms.get()

    status_label.config(text='Status: Processing with Gemini AI...', fg='blue')
    main_window.update()

    try:
        client = genai.Client(api_key=GEMINI_API_KEY)

        instructions = (
            f"Summarize this lecture material (including any text, diagrams, charts, or infographic elements) "
            f"into well-structured Markdown notes.\n"
            f"Title: {title}\n"
            f"Length: {length}\n"
            f"Include key terms: {terms_wanted}\n"
        )

        if uploaded_image_mime == 'multi_pdf_pages':
            contents = [instructions] + uploaded_image_bytes
        elif has_image:
            image_part = types.Part.from_bytes(data=uploaded_image_bytes, mime_type=uploaded_image_mime)
            contents = [instructions, image_part]
            if lecture and not lecture.startswith('[Infographic / Image attached:'):
                contents.append(f"\nAdditional Notes:\n{lecture}")
        else:
            contents = f"{instructions}\nLecture Text:\n{lecture}"

        response = client.models.generate_content(
            model='gemini-3.5-flash-lite',
            contents=contents,
        )

        notes_result = response.text

        notes_text.delete('1.0', tk.END)
        notes_text.insert('1.0', notes_result)

        status_label.config(text='Status: Notes generated successfully with AI!', fg='green')

    except Exception as e:
        messagebox.showerror('API Error', f'Failed to connect to Gemini API:\n{e}')
        status_label.config(text='Status: AI Generation Failed', fg='red')


def clear_screen():
    global uploaded_image_bytes, uploaded_image_mime
    uploaded_image_bytes = None
    uploaded_image_mime = None
    title_entry.delete(0, tk.END)
    lecture_text.delete('1.0', tk.END)
    notes_text.delete('1.0', tk.END)
    pdf_name_label.config(text='No file selected')
    input_method.set('Paste Transcript')
    note_length.set('Standard')
    include_terms.set(False)
    status_label.config(text='Status: Ready', fg='black')


def export_markdown():
    notes = notes_text.get('1.0', tk.END).strip()
    if notes == '':
        messagebox.showwarning('No Notes', 'Please generate notes before exporting.')
        status_label.config(text='Status: Export failed - No notes', fg='red')
    else:
        file_path = filedialog.asksaveasfilename(
            defaultextension='.md',
            filetypes=[('Markdown Files', '*.md'), ('Text Files', '*.txt')]
        )
        if file_path:
            with open(file_path, 'w', encoding='utf-8') as file:
                file.write(notes)
            status_label.config(text='Status: Notes Exported Successfully!', fg='green')
            messagebox.showinfo('Success', 'File Saved Successfully!')


heading_label = tk.Label(main_window, text='Lecture-to-Notes Summarizer', font=('Arial', 19, 'bold'))
heading_label.grid(row=0, column=0, padx=10, pady=15)

form_frame = tk.Frame(main_window)
form_frame.grid(row=1, column=0, padx=20, sticky='w')

lecture_title_label = tk.Label(form_frame, text='Lecture Title:')
lecture_title_label.grid(row=0, column=0, padx=5, pady=8, sticky='w')

title_entry = tk.Entry(form_frame, width=91)
title_entry.grid(row=0, column=1, columnspan=3, padx=5, pady=8, sticky='w')

input_label = tk.Label(form_frame, text='Input Method:')
input_label.grid(row=1, column=0, padx=5, pady=8, sticky='w')

paste_button = tk.Radiobutton(form_frame, text='Paste Transcript', variable=input_method, value='Paste Transcript')
paste_button.grid(row=1, column=1, padx=5, pady=8, sticky='w')

pdf_button = tk.Radiobutton(form_frame, text='Upload PDF', variable=input_method, value='Upload PDF')
pdf_button.grid(row=1, column=2, padx=5, pady=8, sticky='w')

pdf_label = tk.Label(form_frame, text='PDF File:')
pdf_label.grid(row=2, column=0, padx=5, pady=8, sticky='w')

pdf_name_label = tk.Label(form_frame, text='No file selected', width=65, anchor='w', relief='sunken')
pdf_name_label.grid(row=2, column=1, columnspan=2, padx=5, pady=8, sticky='w')

browse_button = tk.Button(form_frame, text='Browse', width=10, command=browse_pdf)
browse_button.grid(row=2, column=3, padx=5, pady=8)

text_frame = tk.Frame(main_window)
text_frame.grid(row=2, column=0, padx=20, pady=8)

left_frame = tk.Frame(text_frame, relief='solid', borderwidth=1)
left_frame.grid(row=0, column=0, padx=6)

lecture_label = tk.Label(left_frame, text='Lecture Text', font=('Arial', 11, 'bold'))
lecture_label.grid(row=0, column=0, sticky='w', padx=8, pady=6)

lecture_text = tk.Text(left_frame, width=48, height=13, wrap='word')
lecture_text.grid(row=1, column=0, padx=(8, 0), pady=(0, 8))

lecture_scrollbar = tk.Scrollbar(left_frame, command=lecture_text.yview)
lecture_scrollbar.grid(row=1, column=1, sticky='ns', pady=(0, 8), padx=(0, 8))
lecture_text.config(yscrollcommand=lecture_scrollbar.set)

right_frame = tk.Frame(text_frame, relief='solid', borderwidth=1)
right_frame.grid(row=0, column=1, padx=6)

notes_label = tk.Label(right_frame, text='Generated Notes', font=('Arial', 11, 'bold'))
notes_label.grid(row=0, column=0, sticky='w', padx=8, pady=6)

notes_text = tk.Text(right_frame, width=48, height=13, wrap='word')
notes_text.grid(row=1, column=0, padx=(8, 0), pady=(0, 8))

notes_scrollbar = tk.Scrollbar(right_frame, command=notes_text.yview)
notes_scrollbar.grid(row=1, column=1, sticky='ns', pady=(0, 8), padx=(0, 8))
notes_text.config(yscrollcommand=notes_scrollbar.set)

options_frame = tk.Frame(main_window)
options_frame.grid(row=3, column=0, padx=35, pady=7, sticky='w')

length_label = tk.Label(options_frame, text='Note Length:')
length_label.grid(row=0, column=0, padx=5)

length_options = ['Short', 'Standard', 'Detailed']
length_menu = tk.OptionMenu(options_frame, note_length, length_options[0], length_options[1], length_options[2])
length_menu.config(width=15)
length_menu.grid(row=0, column=1, padx=10)

keyterms_checkbox = tk.Checkbutton(options_frame, text='Include Key Terms', variable=include_terms)
keyterms_checkbox.grid(row=0, column=2, padx=18)

button_frame = tk.Frame(main_window)
button_frame.grid(row=4, column=0, pady=12)

generate_button = tk.Button(button_frame, text='Generate Notes', width=20, command=generate_notes, bg='#D2E8FA')
generate_button.grid(row=0, column=0, padx=8)

clear_button = tk.Button(button_frame, text='Clear', width=20, command=clear_screen, bg='#D2E8FA')
clear_button.grid(row=0, column=1, padx=8)

export_button = tk.Button(button_frame, text='Export Markdown', width=20, command=export_markdown, bg='#D2E8FA')
export_button.grid(row=0, column=2, padx=8)

status_label = tk.Label(main_window, text='Status: Ready')
status_label.grid(row=5, column=0, padx=35, pady=5, sticky='w')

main_window.mainloop()
