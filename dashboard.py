import argparse
import csv
import os
import queue
import shutil
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk

from soil_model import (
    CAPACITY_MM,
    INITIAL_WATER_MM,
    SIMULATION_HOURS,
    SIMULATION_MINUTES,
    STEP_MINUTES,
)


ROOT_DIR = Path(__file__).resolve().parent
DRY_THRESHOLD_PERCENT = 40.0
ZONE_COLORS = ("#2b8a3e", "#1971c2", "#e67700")


class IrrigationDashboard:
    def __init__(self, root: tk.Tk, host: str, port: int):
        self.root = root
        self.host = host
        self.port = port
        self.events = queue.Queue()
        self.controller_process = None
        self.simulator_process = None
        self.running = False
        self.controller_ready = False
        self.start_deadline = 0.0
        self.output_path = None
        self.run_output_path = None
        self.csv_offset = 0
        self.csv_pending = ""
        self.csv_header = None

        self.water_l = 0.0
        self.dry_zone_hours = [0.0, 0.0, 0.0]
        self.last_valve_open = False
        self.last_state = [INITIAL_WATER_MM * 100 / CAPACITY_MM] * 3
        self.history = [(0, tuple(self.last_state))]

        self.mode_var = tk.StringVar(value="average")
        self.seed_var = tk.StringVar(value="42")
        self.delay_var = tk.StringVar(value="40")
        self.output_var = tk.StringVar(value="irrigation_demo.csv")
        self.status_var = tk.StringVar(value=f"Broker: {host}:{port} — várakozás indításra")
        self.time_var = tk.StringVar(value="1. nap 00:00")
        self.decision_var = tk.StringVar(value="—")
        self.water_var = tk.StringVar(value="0,00 L")
        self.dry_var = tk.StringVar(value="0,00 zónaóra")
        self.valve_var = tk.StringVar(value="ZÁRVA")
        self.zone_vars = [tk.StringVar(value="60,0%") for _ in range(3)]

        self._build_ui()
        self.root.protocol("WM_DELETE_WINDOW", self.close)
        self.root.after(100, self._redraw_chart)
        self.root.after(50, self._poll)

    def _build_ui(self):
        self.root.title("Ipar 4.0 – öntözési szimuláció")
        self.root.geometry("1120x760")
        self.root.minsize(900, 620)

        style = ttk.Style(self.root)
        style.configure("Title.TLabel", font=("Segoe UI", 18, "bold"))
        style.configure("Metric.TLabel", font=("Segoe UI", 16, "bold"))
        style.configure("Small.TLabel", foreground="#52606d")

        page = ttk.Frame(self.root, padding=16)
        page.pack(fill="both", expand=True)

        header = ttk.Frame(page)
        header.pack(fill="x", pady=(0, 12))
        ttk.Label(header, text="Öntözési szimuláció", style="Title.TLabel").pack(anchor="w")
        ttk.Label(
            header,
            textvariable=self.status_var,
            style="Small.TLabel",
        ).pack(anchor="w", pady=(4, 0))

        controls = ttk.LabelFrame(page, text="Futtatás", padding=10)
        controls.pack(fill="x", pady=(0, 12))
        ttk.Label(controls, text="Vezérlési mód").grid(row=0, column=0, sticky="w")
        self.mode_box = ttk.Combobox(
            controls,
            textvariable=self.mode_var,
            values=("single", "average"),
            state="readonly",
            width=12,
        )
        self.mode_box.grid(row=1, column=0, sticky="w", padx=(0, 16))
        ttk.Label(controls, text="Seed").grid(row=0, column=1, sticky="w")
        self.seed_entry = ttk.Entry(controls, textvariable=self.seed_var, width=9)
        self.seed_entry.grid(row=1, column=1, sticky="w", padx=(0, 16))
        ttk.Label(controls, text="Szünet lépésenként (ms)").grid(row=0, column=2, sticky="w")
        self.delay_entry = ttk.Entry(controls, textvariable=self.delay_var, width=9)
        self.delay_entry.grid(row=1, column=2, sticky="w", padx=(0, 16))
        self.start_button = ttk.Button(controls, text="Indítás", command=self.start_run)
        self.start_button.grid(row=1, column=3, padx=(0, 8))
        self.stop_button = ttk.Button(
            controls, text="Leállítás", command=self.stop_run, state="disabled"
        )
        self.stop_button.grid(row=1, column=4)
        ttk.Label(
            controls,
            text="single: 2. zóna  •  average: 3 zóna átlaga  •  vezérlés: 50/60%",
            style="Small.TLabel",
        ).grid(row=0, column=5, rowspan=2, sticky="e", padx=(16, 0))
        ttk.Label(controls, text="CSV fájlnév / útvonal").grid(
            row=2, column=0, sticky="w", pady=(8, 0)
        )
        self.output_entry = ttk.Entry(controls, textvariable=self.output_var)
        self.output_entry.grid(row=2, column=1, columnspan=4, sticky="ew", pady=(8, 0), padx=(0, 8))
        self.browse_button = ttk.Button(controls, text="Tallózás…", command=self.choose_output)
        self.browse_button.grid(row=2, column=5, sticky="w", pady=(8, 0))
        controls.columnconfigure(1, weight=1)
        controls.columnconfigure(5, weight=1)

        metrics = ttk.Frame(page)
        metrics.pack(fill="x", pady=(0, 12))
        self._metric(metrics, 0, "Modellidő", self.time_var)
        self._metric(metrics, 1, "Döntési érték", self.decision_var)
        self._metric(metrics, 2, "Felhasznált víz", self.water_var)
        self._metric(metrics, 3, "40% alatti zónaidő", self.dry_var)
        self._metric(metrics, 4, "Szelep", self.valve_var)
        for column in range(5):
            metrics.columnconfigure(column, weight=1)

        body = ttk.Frame(page)
        body.pack(fill="both", expand=True)
        graph_frame = ttk.LabelFrame(body, text="Talajmodell nedvessége", padding=8)
        graph_frame.pack(side="left", fill="both", expand=True, padx=(0, 10))
        legend = ttk.Frame(graph_frame)
        legend.pack(fill="x", pady=(0, 4))
        for index, (color, variable) in enumerate(zip(ZONE_COLORS, self.zone_vars), 1):
            label = ttk.Label(legend, text=f"● Zóna {index}: ")
            label.pack(side="left")
            label.configure(foreground=color)
            ttk.Label(legend, textvariable=variable).pack(side="left", padx=(0, 12))
        ttk.Label(
            graph_frame,
            text="A folytonos vonalak a modellállapotot mutatják; a szaggatott vonal a 40%-os küszöb.",
            style="Small.TLabel",
        ).pack(anchor="w", pady=(0, 4))
        self.chart = tk.Canvas(
            graph_frame,
            width=760,
            height=390,
            background="white",
            highlightthickness=1,
            highlightbackground="#cbd5e1",
        )
        self.chart.pack(fill="both", expand=True)
        self.chart.bind("<Configure>", self._redraw_chart)

        log_frame = ttk.LabelFrame(body, text="Eseménynapló", padding=8)
        log_frame.pack(side="right", fill="y")
        self.log_box = tk.Text(
            log_frame,
            width=34,
            height=24,
            wrap="word",
            state="disabled",
            background="#f8fafc",
            relief="flat",
        )
        self.log_box.pack(fill="both", expand=True)

    @staticmethod
    def _metric(parent, column, title, variable):
        box = ttk.LabelFrame(parent, text=title, padding=(10, 7))
        box.grid(row=0, column=column, sticky="nsew", padx=(0 if column == 0 else 6, 0))
        ttk.Label(box, textvariable=variable, style="Metric.TLabel").pack(anchor="w")

    def _append_log(self, message):
        self.log_box.configure(state="normal")
        self.log_box.insert("end", message + "\n")
        self.log_box.see("end")
        self.log_box.configure(state="disabled")

    def choose_output(self):
        current = Path(self.output_var.get().strip() or "irrigation_demo.csv").expanduser()
        if current.is_absolute():
            initial_dir = current.parent
        else:
            candidate_dir = ROOT_DIR / current.parent
            initial_dir = candidate_dir if candidate_dir.is_dir() else ROOT_DIR
        selected = filedialog.asksaveasfilename(
            parent=self.root,
            title="A CSV napló mentési helye",
            initialdir=initial_dir,
            initialfile=current.name,
            defaultextension=".csv",
            filetypes=(("CSV fájl", "*.csv"), ("Minden fájl", "*.*")),
            confirmoverwrite=False,
        )
        if selected:
            self.output_var.set(selected)

    def start_run(self):
        if self.running:
            return
        try:
            seed = int(self.seed_var.get())
            delay_ms = int(self.delay_var.get())
            if delay_ms < 1 or delay_ms > 5000:
                raise ValueError
        except ValueError:
            self.status_var.set("A seed egész szám, a szünet 1 és 5000 ms közötti legyen.")
            return

        filename = self.output_var.get().strip()
        if not filename:
            self.status_var.set("Adj meg egy CSV-fájlnevet vagy válassz mentési helyet.")
            return
        output_path = Path(filename).expanduser()
        if not output_path.suffix:
            output_path = output_path.with_suffix(".csv")
        elif output_path.suffix.lower() != ".csv":
            self.status_var.set("A napló fájlnevének .csv kiterjesztésűnek kell lennie.")
            return
        if not output_path.is_absolute():
            output_path = ROOT_DIR / output_path
        output_path = output_path.resolve()
        if not output_path.parent.is_dir():
            self.status_var.set(f"A megadott mappa nem található: {output_path.parent}")
            return
        if self.run_output_path is not None and self.run_output_path.exists():
            if not messagebox.askyesno(
                "Korábbi mentetlen eredmény",
                "Az előző eredményt nem sikerült elmenteni. Elveted, és új futást indítasz?",
                parent=self.root,
            ):
                return
            self._discard_run_output()
            if self.run_output_path is not None:
                self.status_var.set("A korábbi ideiglenes CSV-t nem sikerült törölni.")
                return
        try:
            with tempfile.NamedTemporaryFile(
                prefix=f".{output_path.stem}.",
                suffix=".csv",
                dir=output_path.parent,
                delete=False,
            ) as temporary_output:
                self.run_output_path = Path(temporary_output.name)
        except OSError as error:
            self.status_var.set(f"Nem sikerült ideiglenes CSV-t létrehozni: {error}")
            return

        self.running = True
        self.controller_ready = False
        self.water_l = 0.0
        self.dry_zone_hours = [0.0, 0.0, 0.0]
        self.last_valve_open = False
        self.last_state = [INITIAL_WATER_MM * 100 / CAPACITY_MM] * 3
        self.history = [(0, tuple(self.last_state))]
        self.csv_offset = 0
        self.csv_pending = ""
        self.csv_header = None
        self.time_var.set("1. nap 00:00")
        self.decision_var.set("—")
        self.water_var.set("0,00 L")
        self.dry_var.set("0,00 zónaóra")
        self.valve_var.set("ZÁRVA")
        for variable in self.zone_vars:
            variable.set("60,0%")
        self.log_box.configure(state="normal")
        self.log_box.delete("1.0", "end")
        self.log_box.configure(state="disabled")
        self._redraw_chart()

        self.output_path = output_path
        self.status_var.set("A vezérlő kapcsolódik a brokerhez…")
        self.start_button.configure(state="disabled")
        self.stop_button.configure(state="normal")
        self._set_inputs_state("disabled")
        self.start_deadline = time.monotonic() + 12

        command = [
            sys.executable,
            "-m",
            "controller",
            "--host",
            self.host,
            "--port",
            str(self.port),
            "--lower-threshold",
            "50",
            "--upper-threshold",
            "60",
        ]
        try:
            self.controller_process = subprocess.Popen(
                command,
                cwd=ROOT_DIR,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
            self._watch_process("controller", self.controller_process)
        except OSError as error:
            self._finish_run(f"Nem sikerült elindítani a vezérlőt: {error}")

    def _set_inputs_state(self, state):
        self.mode_box.configure(state="readonly" if state == "normal" else "disabled")
        self.seed_entry.configure(state=state)
        self.delay_entry.configure(state=state)
        self.output_entry.configure(state=state)
        self.browse_button.configure(state=state)

    def _watch_process(self, role, process):
        thread = threading.Thread(
            target=self._read_process_output,
            args=(role, process),
            daemon=True,
        )
        thread.start()

    def _read_process_output(self, role, process):
        if process.stdout is not None:
            for line in process.stdout:
                self.events.put(("line", role, process, line.rstrip()))
        self.events.put(("exit", role, process, process.wait()))

    def _launch_simulator(self):
        if not self.running or self.simulator_process is not None:
            return
        delay_seconds = int(self.delay_var.get()) / 1000
        command = [
            sys.executable,
            "-m",
            "simulator",
            "--host",
            self.host,
            "--port",
            str(self.port),
            "--mode",
            self.mode_var.get(),
            "--seed",
            self.seed_var.get(),
            "--step-delay",
            str(delay_seconds),
            "--output",
            str(self.run_output_path),
        ]
        try:
            self.simulator_process = subprocess.Popen(
                command,
                cwd=ROOT_DIR,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                text=True,
                encoding="utf-8",
                errors="replace",
                bufsize=1,
            )
            self._watch_process("simulator", self.simulator_process)
            self.status_var.set(f"Fut a {self.mode_var.get()} mód — {self.output_path.name}")
            self._append_log(f"Indítás: {self.mode_var.get()}, seed={self.seed_var.get()}.")
        except OSError as error:
            self._finish_run(f"Nem sikerült elindítani a szimulátort: {error}")

    def _poll(self):
        while True:
            try:
                event = self.events.get_nowait()
            except queue.Empty:
                break
            if event[0] == "line":
                _, role, process, line = event
                current = (
                    self.controller_process if role == "controller"
                    else self.simulator_process
                )
                if process is not current:
                    continue
                if role == "controller" and line.startswith("Listening on"):
                    self.controller_ready = True
                    self.status_var.set("A vezérlő csatlakozott; indul a szimulátor…")
                    self._launch_simulator()
                elif line:
                    self._append_log(line)
            else:
                _, role, process, code = event
                current = (
                    self.controller_process if role == "controller"
                    else self.simulator_process
                )
                if process is not current:
                    continue
                if role == "simulator":
                    self._consume_csv()
                    if self.running:
                        if code == 0:
                            self._finish_run(
                                "A futás befejeződött.", ask_to_save=True
                            )
                        else:
                            self._finish_run(
                                f"A szimulátor hibával állt le (kilépési kód: {code}).",
                                ask_to_save=True,
                                partial=True,
                            )
                elif role == "controller" and self.running and not self.controller_ready:
                    self._finish_run(
                        "A vezérlő nem tudott csatlakozni. Ellenőrizd, hogy fut-e a Mosquitto broker."
                    )

        if self.running and self.simulator_process is not None:
            self._consume_csv()
        elif self.running and not self.controller_ready and time.monotonic() > self.start_deadline:
            self._finish_run(
                "A broker nem válaszolt. Indítsd el a Mosquitto brokert, majd próbáld újra."
            )
        self.root.after(50, self._poll)

    def _consume_csv(self):
        if self.run_output_path is None or not self.run_output_path.exists():
            return
        try:
            with self.run_output_path.open("r", encoding="utf-8", newline="") as output:
                output.seek(self.csv_offset)
                chunk = output.read()
                self.csv_offset = output.tell()
        except OSError:
            return
        if not chunk:
            return

        lines = (self.csv_pending + chunk).split("\n")
        self.csv_pending = lines.pop()
        for line in lines:
            line = line.rstrip("\r")
            if not line:
                continue
            try:
                values = next(csv.reader([line]))
            except (csv.Error, StopIteration):
                continue
            if self.csv_header is None:
                self.csv_header = values
                continue
            if len(values) != len(self.csv_header):
                continue
            self._accept_row(dict(zip(self.csv_header, values)))

    def _accept_row(self, row):
        try:
            minute = int(row["minute"])
            before = [float(row[f"zone_{zone}_before_percent"]) for zone in (1, 2, 3)]
            after = [float(row[f"zone_{zone}_after_percent"]) for zone in (1, 2, 3)]
            valve_open = row["valve_open"] == "1"
            decision = float(row["decision_moisture_percent"])
            applied = float(row["applied_water_l"])
        except (KeyError, TypeError, ValueError):
            return

        model_minutes = minute + STEP_MINUTES
        was_below = [value < DRY_THRESHOLD_PERCENT for value in self.last_state]
        is_below = [value < DRY_THRESHOLD_PERCENT for value in before]
        step_hours = STEP_MINUTES / 60
        for index in range(3):
            if is_below[index]:
                self.dry_zone_hours[index] += step_hours
            if not was_below[index] and is_below[index]:
                self._append_log(
                    f"{self._format_model_time(model_minutes)} — "
                    f"Zóna {index + 1} 40% alá csökkent."
                )
            elif was_below[index] and not is_below[index]:
                self._append_log(
                    f"{self._format_model_time(model_minutes)} — "
                    f"Zóna {index + 1} visszakerült 40% fölé."
                )

        self.water_l += applied
        if valve_open != self.last_valve_open:
            state = "NYITVA" if valve_open else "ZÁRVA"
            self._append_log(
                f"{self._format_model_time(model_minutes)} — Szelep {state}; "
                f"döntés: {decision:.1f}%; összes víz: {self.water_l:.2f} L."
            )

        self.time_var.set(self._format_model_time(model_minutes))
        self.decision_var.set(f"{decision:.1f}%")
        self.water_var.set(f"{self.water_l:.2f} L")
        self.dry_var.set(f"{sum(self.dry_zone_hours):.2f} zónaóra")
        self.valve_var.set("NYITVA" if valve_open else "ZÁRVA")
        for index, value in enumerate(after):
            self.zone_vars[index].set(f"{value:.1f}%")

        previous_point = self.history[-1]
        current_point = (model_minutes, tuple(after))
        self.history.append(current_point)
        self._draw_segment(previous_point, current_point)
        self.last_state = after
        self.last_valve_open = valve_open

    @staticmethod
    def _format_model_time(minutes):
        day, minute_in_day = divmod(minutes, 24 * 60)
        return f"{day + 1}. nap {minute_in_day // 60:02d}:{minute_in_day % 60:02d}"

    def _chart_coordinates(self, minute, value):
        width = self.chart.winfo_width() or 760
        height = self.chart.winfo_height() or 390
        left, right, top, bottom = 54, 18, 24, 42
        x = left + minute / SIMULATION_MINUTES * (width - left - right)
        y = top + (100 - value) / 100 * (height - top - bottom)
        return x, y

    def _redraw_chart(self, _event=None):
        if not hasattr(self, "chart"):
            return
        self.chart.delete("all")
        width = self.chart.winfo_width() or 760
        height = self.chart.winfo_height() or 390
        left, right, top, bottom = 54, 18, 24, 42
        plot_width = width - left - right
        plot_height = height - top - bottom

        for value in range(0, 101, 20):
            y = top + (100 - value) / 100 * plot_height
            self.chart.create_line(left, y, width - right, y, fill="#e2e8f0")
            self.chart.create_text(left - 9, y, text=str(value), anchor="e", fill="#52606d")
        threshold_y = top + (100 - DRY_THRESHOLD_PERCENT) / 100 * plot_height
        self.chart.create_line(
            left, threshold_y, width - right, threshold_y,
            fill="#c92a2a", dash=(6, 4), width=2,
        )
        for hour in range(0, SIMULATION_HOURS + 1, 24):
            x = left + hour / SIMULATION_HOURS * plot_width
            self.chart.create_line(x, top, x, height - bottom, fill="#f1f5f9")
            self.chart.create_text(x, height - bottom + 16, text=f"{hour} h", fill="#52606d")
        self.chart.create_text(17, top + plot_height / 2, text="%", fill="#52606d")
        self.chart.create_text(
            left + plot_width / 2, height - 8,
            text="Szimulált idő", fill="#52606d",
        )

        for zone, color in enumerate(ZONE_COLORS):
            coordinates = []
            for minute, moisture in self.history:
                coordinates.extend(self._chart_coordinates(minute, moisture[zone]))
            if len(coordinates) >= 4:
                self.chart.create_line(*coordinates, fill=color, width=2, smooth=False)

    def _draw_segment(self, previous, current):
        if len(self.history) > 1:
            for zone, color in enumerate(ZONE_COLORS):
                x1, y1 = self._chart_coordinates(previous[0], previous[1][zone])
                x2, y2 = self._chart_coordinates(current[0], current[1][zone])
                self.chart.create_line(x1, y1, x2, y2, fill=color, width=2, tags="series")

    def _finish_run(self, message, *, ask_to_save=False, partial=False):
        self.running = False
        self.status_var.set(message)
        self.start_button.configure(state="normal")
        self.stop_button.configure(state="disabled")
        self._set_inputs_state("normal")
        self._stop_process(self.simulator_process)
        self._stop_process(self.controller_process)
        self.simulator_process = None
        self.controller_process = None
        if ask_to_save:
            self._prompt_save_results(message, partial=partial)
        else:
            self._discard_run_output()

    def _prompt_save_results(self, message, *, partial=False):
        temporary_path = self.run_output_path
        if (
            temporary_path is None
            or not temporary_path.exists()
            or temporary_path.stat().st_size == 0
            or len(self.history) <= 1
        ):
            self._discard_run_output()
            self.status_var.set(f"{message} Nem keletkezett menthető CSV-adat.")
            return

        detail = (
            "az eddig elkészült részleges eredményeket"
            if partial else "az eredményeket"
        )
        destination = self.output_path
        if not messagebox.askyesno(
            "Eredmények mentése",
            f"{message}\n\nSzeretnéd elmenteni {detail} ide?\n{destination}",
            parent=self.root,
        ):
            self._discard_run_output()
            self.status_var.set(f"{message} Az eredményeket nem mentettem.")
            return

        if destination.exists() and not messagebox.askyesno(
            "Fájl felülírása",
            f"A fájl már létezik. Felülírjam?\n{destination}",
            parent=self.root,
        ):
            selected = filedialog.asksaveasfilename(
                parent=self.root,
                title="Eredmények mentése más néven",
                initialdir=destination.parent,
                initialfile=destination.name,
                defaultextension=".csv",
                filetypes=(("CSV fájl", "*.csv"), ("Minden fájl", "*.*")),
                confirmoverwrite=True,
            )
            if not selected:
                self._discard_run_output()
                self.status_var.set(f"{message} A mentést megszakítottad.")
                return
            destination = Path(selected).expanduser().resolve()

        staging_path = None
        try:
            with tempfile.NamedTemporaryFile(
                prefix=f".{destination.stem}.",
                suffix=".saving",
                dir=destination.parent,
                delete=False,
            ) as staged_output:
                staging_path = Path(staged_output.name)
                with temporary_path.open("rb") as source:
                    shutil.copyfileobj(source, staged_output)
            os.replace(staging_path, destination)
            temporary_path.unlink(missing_ok=True)
            self.run_output_path = None
            self.output_path = destination
            self.output_var.set(str(destination))
            result_type = "részleges eredmények" if partial else "eredmények"
            self.status_var.set(f"{message} Mentve: {destination.name}")
            self._append_log(f"A {result_type} mentve: {destination}")
        except OSError as error:
            if staging_path is not None:
                try:
                    staging_path.unlink(missing_ok=True)
                except OSError:
                    pass
            messagebox.showerror(
                "Mentési hiba",
                f"Nem sikerült elmenteni a fájlt: {error}\n\n"
                f"Az ideiglenes eredmény megmaradt itt:\n{temporary_path}",
                parent=self.root,
            )
            self.status_var.set(f"{message} A mentés nem sikerült; az ideiglenes fájl megmaradt.")

    def _discard_run_output(self):
        if self.run_output_path is None:
            return
        try:
            self.run_output_path.unlink(missing_ok=True)
        except OSError as error:
            self.status_var.set(f"Nem sikerült törölni az ideiglenes CSV-t: {error}")
        else:
            self.run_output_path = None

    def stop_run(self):
        if not self.running:
            return
        self.running = False
        self._stop_process(self.simulator_process)
        self._stop_process(self.controller_process)
        self._consume_csv()
        self.simulator_process = None
        self.controller_process = None
        self.status_var.set("A futás leállt.")
        self.start_button.configure(state="normal")
        self.stop_button.configure(state="disabled")
        self._set_inputs_state("normal")
        self._prompt_save_results("A futás leállt.", partial=True)

    @staticmethod
    def _stop_process(process):
        if process is None or process.poll() is not None:
            return
        process.terminate()
        try:
            process.wait(timeout=1.5)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait(timeout=1.5)

    def close(self):
        if self.running:
            self.stop_run()
        self._stop_process(self.simulator_process)
        self._stop_process(self.controller_process)
        self.root.destroy()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--host", default="127.0.0.1", help="Mosquitto broker címe")
    parser.add_argument("--port", type=int, default=1883, help="Mosquitto broker portja")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535:
        parser.error("--port must be between 1 and 65535")

    root = tk.Tk()
    IrrigationDashboard(root, args.host, args.port)
    root.mainloop()


if __name__ == "__main__":
    main()
