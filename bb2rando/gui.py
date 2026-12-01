"""tkinter window for the randomizer."""
import os
import queue
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from . import __version__
from .settings import GRADE_LABEL, MAX_SEED, Settings, SettingsError, random_seed

GRADE_HELP = {
    'leicht': "Ähnlich starke Pokémon (Basiswerte ±10 %).",
    'mittel': "Größere Streuung (Basiswerte ±30 %).",
    'schwer': "Jedes Pokémon möglich – auch voll entwickelte auf Route 1.",
}


class App(ttk.Frame):
    def __init__(self, master):
        super().__init__(master, padding=12)
        self.master = master
        self.queue = queue.Queue()
        self.worker = None

        self.rom_path = tk.StringVar()
        self.grade = tk.StringVar(value='leicht')
        self.legendaries = tk.StringVar(value='aus')
        self.starters = tk.BooleanVar(value=True)
        self.wild = tk.BooleanVar(value=True)
        self.trainers = tk.BooleanVar(value=True)
        self.rare_candy = tk.BooleanVar(value=False)
        self.regional_forms = tk.BooleanVar(value=False)
        self.final_on = tk.BooleanVar(value=False)
        self.final_level = tk.StringVar(value='60')
        self.seed = tk.StringVar(value=str(random_seed()))
        self.code = tk.StringVar()
        self.status = tk.StringVar(value="ROM auswählen, Optionen setzen, „Randomisieren“ klicken.")

        self._build()
        for v in (self.grade, self.legendaries, self.starters, self.wild, self.trainers, self.rare_candy,
                  self.regional_forms, self.final_on, self.final_level, self.seed):
            v.trace_add('write', lambda *_: self._update_code())
        self._update_code()

    # ---------------------------------------------------------------- layout
    def _build(self):
        self.grid(sticky='nsew')
        self.columnconfigure(1, weight=1)
        row = 0

        ttk.Label(self, text="ROM (Boundless Black 2 v1.0.4/1.0.6):").grid(row=row, column=0, sticky='w')
        ttk.Entry(self, textvariable=self.rom_path, width=34).grid(row=row, column=1, sticky='ew', padx=6)
        ttk.Button(self, text="Durchsuchen …", command=self._pick_rom).grid(row=row, column=2)
        row += 1

        grade_box = ttk.LabelFrame(self, text="Randomize-Grad", padding=8)
        grade_box.grid(row=row, column=0, columnspan=3, sticky='ew', pady=(10, 0))
        for i, g in enumerate(('leicht', 'mittel', 'schwer')):
            ttk.Radiobutton(grade_box, text=GRADE_LABEL[g], value=g, variable=self.grade).grid(
                row=i, column=0, sticky='w')
            ttk.Label(grade_box, text=GRADE_HELP[g], foreground='#555').grid(row=i, column=1, sticky='w', padx=8)
        ttk.Label(grade_box, text="Level bleiben immer gleich.", foreground='#555').grid(
            row=3, column=0, columnspan=2, sticky='w', pady=(4, 0))
        row += 1

        opt = ttk.LabelFrame(self, text="Optionen", padding=8)
        opt.grid(row=row, column=0, columnspan=3, sticky='ew', pady=(10, 0))
        leg = ttk.Frame(opt)
        leg.grid(row=0, column=0, sticky='w')
        ttk.Label(leg, text="Legendäre:").pack(side='left')
        for value, label in (('aus', 'Aus'), ('selten', 'Selten'), ('an', 'An')):
            ttk.Radiobutton(leg, text=label, value=value, variable=self.legendaries).pack(side='left', padx=(6, 0))
        ttk.Label(leg, text="(Selten: nur wenige, auf seltenen Plätzen)", foreground='#555').pack(side='left', padx=6)
        ttk.Checkbutton(opt, text="Regionalformen (Alola, Galar, Hisui, Paldea)",
                        variable=self.regional_forms).grid(row=5, column=0, sticky='w')
        fin = ttk.Frame(opt)
        fin.grid(row=6, column=0, sticky='w')
        ttk.Checkbutton(fin, text="Nur voll entwickelte Pokémon ab Level", variable=self.final_on).pack(side='left')
        ttk.Spinbox(fin, from_=2, to=100, width=4, textvariable=self.final_level).pack(side='left', padx=4)
        ttk.Checkbutton(opt, text="Starter randomisieren", variable=self.starters).grid(row=1, column=0, sticky='w')
        ttk.Checkbutton(opt, text="Wilde Pokémon randomisieren", variable=self.wild).grid(row=2, column=0, sticky='w')
        ttk.Checkbutton(opt, text="Trainer randomisieren", variable=self.trainers).grid(row=3, column=0, sticky='w')
        ttk.Checkbutton(opt, text="Sonderbonbons im Pokémarkt (10 ₽)", variable=self.rare_candy).grid(
            row=4, column=0, sticky='w')
        row += 1

        seed_box = ttk.LabelFrame(self, text="Seed & Settings-Code", padding=8)
        seed_box.grid(row=row, column=0, columnspan=3, sticky='ew', pady=(10, 0))
        seed_box.columnconfigure(1, weight=1)
        ttk.Label(seed_box, text="Seed:").grid(row=0, column=0, sticky='w')
        ttk.Entry(seed_box, textvariable=self.seed, width=14).grid(row=0, column=1, sticky='w', padx=6)
        ttk.Button(seed_box, text="Zufällig", command=lambda: self.seed.set(str(random_seed()))).grid(
            row=0, column=2, sticky='e')
        ttk.Label(seed_box, text="Code:").grid(row=1, column=0, sticky='w', pady=(6, 0))
        ttk.Entry(seed_box, textvariable=self.code, width=24).grid(row=1, column=1, sticky='ew', padx=6, pady=(6, 0))
        btns = ttk.Frame(seed_box)
        btns.grid(row=1, column=2, pady=(6, 0))
        ttk.Button(btns, text="Kopieren", command=self._copy_code).pack(side='left')
        ttk.Button(btns, text="Übernehmen", command=self._apply_code).pack(side='left', padx=(4, 0))
        ttk.Label(seed_box, text="Gleicher Code = gleiche ROM. Schick ihn deinen Mitspielern.",
                  foreground='#555').grid(row=2, column=0, columnspan=3, sticky='w', pady=(4, 0))
        row += 1

        self.go = ttk.Button(self, text="Randomisieren", command=self._start)
        self.go.grid(row=row, column=0, columnspan=3, sticky='ew', pady=(12, 4))
        row += 1
        self.bar = ttk.Progressbar(self, maximum=1.0)
        self.bar.grid(row=row, column=0, columnspan=3, sticky='ew')
        row += 1
        ttk.Label(self, textvariable=self.status, wraplength=520).grid(row=row, column=0, columnspan=3, sticky='w',
                                                                      pady=(4, 0))

    # ---------------------------------------------------------------- settings
    def _settings(self):
        seed_txt = self.seed.get().strip()
        if not seed_txt.isdigit() or int(seed_txt) > MAX_SEED:
            raise SettingsError(f"Seed muss eine Zahl zwischen 0 und {MAX_SEED} sein.")
        return Settings(grade=self.grade.get(), legendaries=self.legendaries.get() == 'an',
                        rare_legendaries=self.legendaries.get() == 'selten',
                        starters=self.starters.get(), wild=self.wild.get(),
                        trainers=self.trainers.get(), seed=int(seed_txt),
                        rare_candy=self.rare_candy.get(), regional_forms=self.regional_forms.get(),
                        final_level=self._final_level())

    def _final_level(self):
        if not self.final_on.get():
            return 0
        txt = self.final_level.get().strip()
        if not txt.isdigit():
            raise SettingsError("Level für 'nur voll entwickelt' muss eine Zahl sein.")
        return int(txt)

    def _update_code(self):
        try:
            self.code.set(self._settings().code())
        except SettingsError:
            self.code.set("")

    def _apply_code(self):
        try:
            s = Settings.from_code(self.code.get())
        except SettingsError as e:
            messagebox.showerror("Settings-Code", str(e))
            return
        self.grade.set(s.grade)
        self.legendaries.set(s.legendary_mode)
        self.starters.set(s.starters)
        self.wild.set(s.wild)
        self.trainers.set(s.trainers)
        self.rare_candy.set(s.rare_candy)
        self.regional_forms.set(s.regional_forms)
        self.final_on.set(bool(s.final_level))
        if s.final_level:
            self.final_level.set(str(s.final_level))
        self.seed.set(str(s.seed))
        self.status.set("Settings-Code übernommen.")

    def _copy_code(self):
        self.master.clipboard_clear()
        self.master.clipboard_append(self.code.get())
        self.status.set("Settings-Code kopiert.")

    def _pick_rom(self):
        path = filedialog.askopenfilename(title="Boundless Black 2 ROM wählen",
                                          filetypes=[("NDS-ROM", "*.nds"), ("Alle Dateien", "*.*")])
        if path:
            self.rom_path.set(path)

    # ---------------------------------------------------------------- run
    def _start(self):
        rom = self.rom_path.get().strip()
        if not rom or not os.path.isfile(rom):
            messagebox.showerror("ROM fehlt", "Bitte zuerst die Boundless-Black-2-ROM auswählen.")
            return
        try:
            s = self._settings()
        except SettingsError as e:
            messagebox.showerror("Einstellungen", str(e))
            return
        if not (s.starters or s.wild or s.trainers or s.rare_candy):
            messagebox.showerror("Einstellungen", "Mindestens eine Option muss aktiv sein.")
            return
        base = os.path.splitext(os.path.basename(rom))[0]
        out = filedialog.asksaveasfilename(
            title="Randomisierte ROM speichern", defaultextension=".nds",
            initialdir=os.path.dirname(rom), initialfile=f"{base}_randomized_{s.code()}.nds",
            filetypes=[("NDS-ROM", "*.nds")])
        if not out:
            return
        if os.path.abspath(out) == os.path.abspath(rom):
            messagebox.showerror("Speichern", "Bitte nicht die Original-ROM überschreiben.")
            return
        self.go.state(['disabled'])
        self.worker = threading.Thread(target=self._work, args=(rom, out, s), daemon=True)
        self.worker.start()
        self.after(100, self._poll)

    def _work(self, rom, out, s):
        from .randomizer import randomize_file
        try:
            warnings, log_path = randomize_file(rom, out, s, progress=lambda f, m: self.queue.put(('p', f, m)))
            self.queue.put(('done', out, log_path, warnings))
        except Exception as e:      # shown to the user, never silently swallowed
            self.queue.put(('error', f"{type(e).__name__}: {e}"))

    def _poll(self):
        try:
            while True:
                msg = self.queue.get_nowait()
                if msg[0] == 'p':
                    self.bar['value'] = msg[1]
                    self.status.set(msg[2])
                elif msg[0] == 'done':
                    _, out, log_path, warnings = msg
                    self.go.state(['!disabled'])
                    text = f"Fertig!\n\nROM: {out}\nLog: {log_path}\n\nSettings-Code: {self.code.get()}"
                    if warnings:
                        text = "Warnung:\n" + "\n".join(warnings) + "\n\n" + text
                    self.status.set(f"Fertig: {os.path.basename(out)}")
                    messagebox.showinfo("Randomizer", text)
                    return
                elif msg[0] == 'error':
                    self.go.state(['!disabled'])
                    self.bar['value'] = 0
                    self.status.set("Fehler – nichts gespeichert.")
                    messagebox.showerror("Fehler", msg[1])
                    return
        except queue.Empty:
            pass
        self.after(100, self._poll)


def run_gui():
    root = tk.Tk()
    root.title(f"Boundless Black 2 Randomizer {__version__}")
    root.resizable(False, False)
    App(root)
    root.mainloop()
