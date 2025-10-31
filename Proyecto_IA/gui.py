# -*- coding: utf-8 -*-
"""
Sistema de Diccionario con Búsqueda DFS por Suma ASCII (Árbol)
==============================================================
Este programa implementa un diccionario con búsqueda DFS basada en sumas ASCII:

Características principales:
--------------------------
1. INTERFAZ GRÁFICA:
   - Ventana Tkinter para configurar y ejecutar búsquedas
   - Visualización del árbol recorrido con FreeSimpleGUI
   - Lista de resultados con definiciones
   - Traza detallada del recorrido DFS

2. MOTOR DE BÚSQUEDA:
   - Organiza palabras por su suma ASCII
   - Implementa DFS (búsqueda en profundidad)
   - Permite buscar palabras cercanas a un valor ASCII objetivo

3. CONFIGURACIÓN FLEXIBLE:
   - Tolerancia (±) respecto al objetivo
   - Grado del árbol (hijos por nodo)
   - Modos de expansión: 
     * "offset": toma valores ASCII a ±1, ±2, ... ±k del actual
     * "nearest": toma los k valores más cercanos disponibles
   - Opción de detener al encontrar objetivo

4. VISUALIZACIÓN:
   - Árbol de búsqueda interactivo
   - Resultados ordenados por cercanía
   - Definiciones completas de palabras
   - Log detallado del recorrido
"""

# ==================== IMPORTACIONES ====================

# Módulos estándar
import os                  # Para manejo de rutas y archivos
import unicodedata        # Para normalización de texto (quitar tildes)
import tkinter as tk      # Biblioteca GUI principal
from tkinter import (     # Componentes específicos de tkinter
    ttk,                 # Widgets temáticos más modernos
    scrolledtext,        # Área de texto con scroll
    filedialog,          # Diálogos abrir/guardar
    messagebox          # Ventanas de mensaje/error
)

# Visualización del árbol
try:
    import FreeSimpleGUI as sg    # Para dibujar el árbol de búsqueda
except Exception:
    sg = None                     # Si no está instalado, se avisará al exportar

# ==================== UTILIDADES BÁSICAS ====================

# Separador usado en el archivo de diccionario
SEPARATOR = "|"

def _norm(s: str) -> str:
    """
    Normaliza un texto: convierte a minúsculas, quita tildes y espacios extras
    
    Args:
        s: Texto a normalizar
        
    Returns:
        Texto normalizado sin tildes ni espacios extra
    """
    s = (s or "").strip().lower()                    # Minúsculas y quitar espacios
    s = unicodedata.normalize("NFD", s)              # Descomponer caracteres con tilde
    return "".join(ch for ch in s                    # Recomponer sin los diacríticos
                  if not unicodedata.combining(ch))   # (marcas de tilde, etc)

def ascii_sum(s: str) -> int:
    """
    Calcula la suma de valores ASCII de los caracteres de un texto
    
    Args:
        s: Texto para calcular suma
        
    Returns:
        Suma total de valores ASCII
    """
    return sum(ord(ch) for ch in (s or ""))

def load_dictionary(path: str):
    """
    Lee archivo de diccionario en formato 'palabra|definición'
    
    Args:
        path: Ruta al archivo de diccionario
        
    Returns:
        Lista de tuplas (palabra, definición)
    """
    entries = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            # Saltar líneas vacías o sin separador
            if not line or SEPARATOR not in line:
                continue
            # Dividir en palabra y definición
            word, definition = line.split(SEPARATOR, 1)
            word = word.strip()
            definition = definition.strip()
            if word:  # Solo agregar si hay palabra
                entries.append((word, definition))
    return entries

# -------------------- Motor de diccionario/DFS --------------------

class DictionaryEngine:
    """
    Motor de búsqueda que implementa DFS sobre un 'árbol' inducido por sumas ASCII.
    - Se indexa el diccionario por suma ASCII de la palabra normalizada.
    - Se define la función children_of(...) para generar hasta K hijos por nodo.
    """
    def __init__(self, data_path: str):
        self.entries = load_dictionary(data_path)
        self.size = len(self.entries)
        # Índice suma -> [(palabra, definición)]
        self._ascii_index = {}
        for w, d in self.entries:
            s = ascii_sum(_norm(w))
            self._ascii_index.setdefault(s, []).append((w, d))

        # Variables de último recorrido (usadas por la GUI y la visualización)
        self.last_visited_nodes = []
        self.last_edges = []

    def words_at(self, s: int):
        return self._ascii_index.get(s, [])

    def existing_sums(self):
        return sorted(self._ascii_index.keys())

    def auto_config_for_query(self, start_node: int, goal_node: int, tolerance: int):
        """
        Heurística simple:
        - Cuenta cuántas sumas ASCII hay en el rango [min(start,goal)±tol, max(start,goal)±tol].
        - Con poca densidad: más hijos y no detenerse para ver más árbol.
        - Con mucha densidad: menos hijos y detenerse para que no se sature.
        """
        sums = self.existing_sums()
        a = min(start_node, goal_node) - tolerance
        b = max(start_node, goal_node) + tolerance
        dens = sum(1 for x in sums if a <= x <= b)

        # Defaults
        branch_mode = "nearest"
        stop_on_goal = True

        if dens < 60:
            branch_k = 5
            stop_on_goal = False
        elif dens < 140:
            branch_k = 3
            stop_on_goal = False
        else:
            branch_k = 2
            stop_on_goal = True

        return branch_k, branch_mode, stop_on_goal

    def children_of(self, s: int, k: int = 2, mode: str = "offset"):
        """
        Devuelve hasta k hijos para el nodo s (suma ASCII), según el modo:
        - mode = "offset": usa offsets ±1..±k (solo si existen en el índice)
        - mode = "nearest": toma los k sumas disponibles más cercanas a s (excluye s)
        """
        all_sums = self.existing_sums()

        if mode == "nearest":
            cand = [x for x in all_sums if x != s]
            cand.sort(key=lambda x: (abs(x - s), x))
            return cand[:k]

        # Por defecto: offsets ±1..±k
        kids = []
        for off in range(1, k + 1):
            for candidate in (s - off, s + off):
                if candidate in self._ascii_index and candidate not in kids:
                    kids.append(candidate)
                    if len(kids) >= k:
                        return kids
        return kids

    def dfs_search(self, start_node: int, goal_node: int, tolerance: int = 50,
                   branch_k: int = 2, branch_mode: str = "offset", stop_on_goal: bool = True):
        """
        Realiza una búsqueda DFS en el árbol inducido por sums ASCII.

        Args:
            start_node (int): suma ASCII inicial
            goal_node (int): suma ASCII objetivo
            tolerance (int): aceptación ±tolerance alrededor del objetivo
            branch_k (int): grado máximo (hijos por nodo)
            branch_mode (str): "offset" o "nearest"
            stop_on_goal (bool): si True, la búsqueda se detiene al encontrar objetivo

        Returns:
            (results, dfs_log)
            - results: lista de (palabra, definición, suma, |s-objetivo|)
            - dfs_log: texto con la traza del recorrido
        """
        dfs_log_lines = []
        results = []
        visited = set()
        visited_order = []
        edges_traversed = []
        found_goal = False

        target_low, target_high = goal_node - tolerance, goal_node + tolerance

        dfs_log_lines.append("═══════════════════════════════════════")
        dfs_log_lines.append("   BÚSQUEDA EN PROFUNDIDAD (ÁRBOL)")
        dfs_log_lines.append("═══════════════════════════════════════")
        dfs_log_lines.append(f"Nodo Inicial (Raíz): {start_node}")
        dfs_log_lines.append(f"Nodo Objetivo: {goal_node}")
        dfs_log_lines.append(f"Tolerancia: ±{tolerance}")
        dfs_log_lines.append(f"Grado (K): {branch_k}  |  Modo: {branch_mode}  |  StopOnGoal: {stop_on_goal}")
        dfs_log_lines.append("")

        def dfs_recursive(node: int, depth: int = 0):
            nonlocal found_goal
            if node in visited:
                return
            if stop_on_goal and found_goal:
                return

            visited.add(node)
            visited_order.append(node)

            indent = "  " * depth
            diff = abs(node - goal_node)
            dfs_log_lines.append(f"{len(visited_order):03d}. {indent}visit {node}  (|Δ|={diff})")

            # Si hay palabras en este nodo y entran en el rango, las agregamos
            if target_low <= node <= target_high:
                for word, definition in self.words_at(node):
                    # Asegurarnos de que la definición no sea None
                    if not definition:
                        # Buscar la definición en las entradas originales si no la tenemos
                        for w, d in self.entries:
                            if w == word:
                                definition = d
                                break
                    results.append((word, definition, node, diff))
                dfs_log_lines.append(f"{indent}✓ {len(self.words_at(node))} palabra(s) dentro de tolerancia")
                found_goal = True if stop_on_goal else found_goal

            # Expandir hijos según configuración
            children = self.children_of(node, k=branch_k, mode=branch_mode)
            for child in children:
                if child not in visited:
                    edges_traversed.append((node, child))
                    dfs_recursive(child, depth + 1)
                    if stop_on_goal and found_goal:
                        return

        # Lanzar DFS
        dfs_recursive(start_node)

        # Guardar recorrido para exportación/visualización
        self.last_visited_nodes = visited_order
        self.last_edges = edges_traversed

        # Ordenar resultados por cercanía
        results.sort(key=lambda x: x[3])

        # Resumen
        dfs_log_lines.append("")
        dfs_log_lines.append("═══════════════════════════════════════")
        dfs_log_lines.append("               RESUMEN")
        dfs_log_lines.append("═══════════════════════════════════════")
        dfs_log_lines.append(f"Nodos visitados: {len(visited_order)}")
        dfs_log_lines.append(f"Aristas recorridas: {len(edges_traversed)}")
        dfs_log_lines.append(f"Resultados: {len(results)} palabra(s)")

        return results, "\n".join(dfs_log_lines)

# -------------------- GUI Tkinter --------------------

class DictionaryApp(tk.Tk):
    def __init__(self, data_path):
        super().__init__()
        self.engine = DictionaryEngine(data_path)

        # Estado del último DFS (para visualización)
        self.last_visited_nodes = None
        self.last_edges = None

        self.title(f"Diccionario DFS — Búsqueda por suma ASCII — {self.engine.size} palabras")
        self.geometry("1500x800")
        self.resizable(True, True)

        # ---- Panel de configuración ----
        config_frame = ttk.LabelFrame(self, text="Configuración DFS", padding=10)
        config_frame.pack(fill="x", padx=8, pady=8)

        # Fila 1: Inicio/Objetivo por número o por texto
        row1 = ttk.Frame(config_frame); row1.pack(fill="x", pady=4)
        ttk.Label(row1, text="Nodo Inicial (suma ASCII):", font=("Arial", 10, "bold")).pack(side="left", padx=5)
        self.start_entry = ttk.Entry(row1, width=15, font=("Arial", 11)); self.start_entry.pack(side="left", padx=5)
        self.start_entry.insert(0, "500")
        ttk.Label(row1, text="  o  texto:").pack(side="left", padx=5)
        self.start_text = ttk.Entry(row1, width=20, font=("Arial", 11)); self.start_text.pack(side="left", padx=5)
        self.start_text.bind("<KeyRelease>", lambda e: self.update_start_ascii())
        self.start_ascii_label = ttk.Label(row1, text="", foreground="blue", font=("Arial", 9))
        self.start_ascii_label.pack(side="left", padx=6)

        row2 = ttk.Frame(config_frame); row2.pack(fill="x", pady=4)
        ttk.Label(row2, text="Nodo Objetivo (suma ASCII):", font=("Arial", 10, "bold")).pack(side="left", padx=5)
        self.goal_entry = ttk.Entry(row2, width=15, font=("Arial", 11)); self.goal_entry.pack(side="left", padx=5)
        self.goal_entry.insert(0, "650")
        ttk.Label(row2, text="  o  texto:").pack(side="left", padx=5)
        self.goal_text = ttk.Entry(row2, width=20, font=("Arial", 11)); self.goal_text.pack(side="left", padx=5)
        self.goal_text.bind("<KeyRelease>", lambda e: self.update_goal_ascii())
        self.goal_ascii_label = ttk.Label(row2, text="", foreground="blue", font=("Arial", 9))
        self.goal_ascii_label.pack(side="left", padx=6)

        # Fila 3: Tolerancia y opciones de ramas
        row3 = ttk.Frame(config_frame); row3.pack(fill="x", pady=4)
        ttk.Label(row3, text="Tolerancia (±):").pack(side="left", padx=5)
        self.tolerance = tk.IntVar(value=50)
        ttk.Spinbox(row3, from_=0, to=500, width=6, textvariable=self.tolerance).pack(side="left", padx=5)

        ttk.Label(row3, text="Grado (hijos por nodo):").pack(side="left", padx=10)
        self.branch_k = tk.IntVar(value=2)
        ttk.Spinbox(row3, from_=1, to=12, width=5, textvariable=self.branch_k).pack(side="left", padx=5)

        ttk.Label(row3, text="Modo hijos:").pack(side="left", padx=10)
        self.branch_mode = tk.StringVar(value="offset")
        ttk.Combobox(row3, textvariable=self.branch_mode,
                     values=["offset", "nearest"], width=10, state="readonly").pack(side="left", padx=5)

        self.stop_on_goal = tk.BooleanVar(value=True)
        ttk.Checkbutton(row3, text="Detener al hallar objetivo", variable=self.stop_on_goal).pack(side="left", padx=12)

        # Fila 4: Botones principales
        row4 = ttk.Frame(config_frame); row4.pack(fill="x", pady=6)
        ttk.Button(row4, text="Ejecutar DFS", command=self.run_dfs).pack(side="left", padx=5)
        ttk.Button(row4, text="Limpiar", command=self.clear_all).pack(side="left", padx=5)
        ttk.Button(row4, text="Ver Árbol", command=self.export_gexf).pack(side="left", padx=5)  # ahora abre FreeSimpleGUI

        # ---- Panel inferior: resultados + traza ----
        bottom = ttk.Frame(self); bottom.pack(fill="both", expand=True, padx=8, pady=8)

        # Lista de resultados
        left = ttk.Frame(bottom); left.pack(side="left", fill="both", expand=True, padx=(0,6))
        ttk.Label(left, text="Resultados (palabra y suma ASCII):", font=("Arial", 10, "bold")).pack(anchor="w")
        self.listbox = tk.Listbox(left, height=25, font=("Consolas", 11))
        self.listbox.pack(fill="both", expand=True)
        self.listbox.bind("<<ListboxSelect>>", self.on_select_word)

        # Detalle/definición
        mid = ttk.Frame(bottom); mid.pack(side="left", fill="both", expand=True, padx=6)
        ttk.Label(mid, text="Definición:", font=("Arial", 10, "bold")).pack(anchor="w")
        self.definition_text = scrolledtext.ScrolledText(mid, height=10, font=("Consolas", 11))
        self.definition_text.pack(fill="both", expand=True)

        # Traza DFS
        right = ttk.Frame(bottom); right.pack(side="left", fill="both", expand=True, padx=(6,0))
        ttk.Label(right, text="Traza DFS:", font=("Arial", 10, "bold")).pack(anchor="w")
        self.dfs_text = scrolledtext.ScrolledText(right, height=25, font=("Consolas", 10))
        self.dfs_text.pack(fill="both", expand=True)

        # Panel de sumas por nodo (opcional)
        sums_frame = ttk.LabelFrame(self, text="Resumen por nodo visitado", padding=8)
        sums_frame.pack(fill="both", expand=False, padx=8, pady=(0,8))
        self.nodes_text = scrolledtext.ScrolledText(sums_frame, height=8, font=("Consolas", 10))
        self.nodes_text.pack(fill="both", expand=True)

    # -------- Callbacks GUI --------

    def update_start_ascii(self):
        txt = self.start_text.get().strip()
        if txt:
            s = ascii_sum(_norm(txt))
            self.start_ascii_label.config(text=f"= {s}")
            # además, escribe el valor en la caja numérica
            self.start_entry.delete(0, tk.END)
            self.start_entry.insert(0, str(s))
        else:
            self.start_ascii_label.config(text="")

    def update_goal_ascii(self):
        txt = self.goal_text.get().strip()
        if txt:
            s = ascii_sum(_norm(txt))
            self.goal_ascii_label.config(text=f"= {s}")
            # además, escribe el valor en la caja numérica
            self.goal_entry.delete(0, tk.END)
            self.goal_entry.insert(0, str(s))
        else:
            self.goal_ascii_label.config(text="")

    def clear_all(self):
        self.listbox.delete(0, tk.END)
        self.definition_text.delete("1.0", tk.END)
        self.dfs_text.delete("1.0", tk.END)
        self.nodes_text.delete("1.0", tk.END)
        self.last_visited_nodes = None
        self.last_edges = None

    def run_dfs(self):
        # Obtener start y goal (permitir por número o por texto)
        try:
            start_node = int(self.start_entry.get().strip()) if self.start_entry.get().strip() else None
        except ValueError:
            start_node = None

        if start_node is None and self.start_text.get().strip():
            start_node = ascii_sum(_norm(self.start_text.get().strip()))

        try:
            goal_node = int(self.goal_entry.get().strip()) if self.goal_entry.get().strip() else None
        except ValueError:
            goal_node = None

        if goal_node is None and self.goal_text.get().strip():
            goal_node = ascii_sum(_norm(self.goal_text.get().strip()))

        if start_node is None or goal_node is None:
            messagebox.showerror("Datos incompletos", "Debes ingresar Nodo Inicial y Nodo Objetivo (o sus textos).")
            return

        tolerance = int(self.tolerance.get())
        
        # --- AUTOCONFIGURACIÓN según densidad de sumas ---
        branch_k, branch_mode, stop_on_goal = self.engine.auto_config_for_query(
            start_node, goal_node, tolerance
        )
        # refleja en los controles para que veas qué eligió
        self.branch_k.set(branch_k)
        self.branch_mode.set(branch_mode)
        self.stop_on_goal.set(stop_on_goal)

        # Limpiar vistas
        self.listbox.delete(0, tk.END)
        self.definition_text.delete("1.0", tk.END)
        self.dfs_text.delete("1.0", tk.END)
        self.nodes_text.delete("1.0", tk.END)

        # Ejecutar DFS
        results, dfs_log = self.engine.dfs_search(
            start_node, goal_node, tolerance,
            branch_k=branch_k, branch_mode=branch_mode, stop_on_goal=stop_on_goal
        )

        # Guardar recorrido para visualización
        self.last_visited_nodes = self.engine.last_visited_nodes
        self.last_edges = self.engine.last_edges

        # === Mostrar RESULTADOS ===
        # 1) Primero, las coincidencias dentro de tolerancia (si hubieron)
        insertados = set()
        primera_definicion = None
        
        # Limpiar área de definición
        self.definition_text.delete("1.0", tk.END)

        for w, d, s, _diff in results:  # 'results' viene del motor (dentro del rango)
            texto = f"{w} (ASCII: {s})"
            # opcional: apéndice corto de la definición para que se vea algo en la lista
            if d:
                texto += f" — {d[:80]}..." if len(d) > 80 else f" — {d}"
                if primera_definicion is None:
                    primera_definicion = d  # Guardar la primera definición completa
            self.listbox.insert(tk.END, texto)
            insertados.add(w)

        # Si hay resultados, mostrar la primera definición y seleccionar en la lista
        if results:
            if primera_definicion:
                self.definition_text.insert(tk.END, primera_definicion)
            else:
                # Intentar buscar la definición de la primera palabra en el diccionario
                primera_palabra = results[0][0]  # w del primer resultado
                for w, d in self.engine.entries:
                    if w == primera_palabra:
                        self.definition_text.insert(tk.END, d)
                        break
                else:
                    self.definition_text.insert(tk.END, "— Definición no encontrada —")
            
            # Seleccionar el primer resultado
            self.listbox.selection_clear(0, tk.END)
            self.listbox.select_set(0)
            self.listbox.see(0)

        # 2) Luego, TODAS las palabras de los nodos visitados (en orden), evitando duplicados
        for node in (self.last_visited_nodes or []):
            for w, d in self.engine.words_at(node):
                if w in insertados:
                    continue
                s = ascii_sum(_norm(w))
                texto = f"{w} (ASCII: {s})"
                if d:
                    texto += f" — {d[:80]}..." if len(d) > 80 else f" — {d}"
                self.listbox.insert(tk.END, texto)
                insertados.add(w)

        # 3) Si no hay nada que mostrar
        if not insertados:
            self.listbox.insert(tk.END, "— No hay palabras en los nodos visitados —")

        # Mostrar traza
        self.dfs_text.insert(tk.END, dfs_log)

        # === Seleccionar/mostrar SIEMPRE la palabra OBJETIVO (si se dio como texto) ===
        goal_word_txt = self.goal_text.get().strip()
        if goal_word_txt:
            # 1) Intenta seleccionar el item de la lista si ya está
            target_prefix = f"{goal_word_txt} (ASCII:"
            found_idx = None
            for i in range(self.listbox.size()):
                if self.listbox.get(i).startswith(target_prefix):
                    found_idx = i
                    break

            if found_idx is not None:
                # Selecciona y muestra su definición
                self.listbox.selection_clear(0, tk.END)
                self.listbox.select_set(found_idx)
                self.listbox.see(found_idx)
                self.on_select_word(None)
            else:
                # 2) Si no está en la lista (p.ej., fuera de tolerancia), igual muestra su definición
                #    y además la inserta en la primera posición para que se vea.
                #    (Esto garantiza que SIEMPRE veas la definición de tu palabra objetivo).
                s_goal = ascii_sum(_norm(goal_word_txt))
                # Buscar definición exacta en el diccionario
                defn = None
                for w, d in self.engine.entries:
                    if w == goal_word_txt:
                        defn = d
                        break

                texto = f"{goal_word_txt} (ASCII: {s_goal})"
                if defn:
                    texto += f" — {defn[:80]}..." if len(defn) > 80 else f" — {defn}"

                # Insertamos al inicio y mostramos definición inmediatamente
                self.listbox.insert(0, texto)
                self.listbox.selection_clear(0, tk.END)
                self.listbox.select_set(0)
                self.listbox.see(0)

                self.definition_text.delete("1.0", tk.END)
                self.definition_text.insert(tk.END, defn if defn else "— Sin definición encontrada —")

        # Resumen por nodo visitado (máx 3 palabras por nodo)
        if self.last_visited_nodes:
            for node in self.last_visited_nodes:
                words = self.engine.words_at(node)
                if not words:
                    continue
                self.nodes_text.insert(tk.END, f"Nodo {node}: {len(words)} palabra(s)\n")
                for w, _ in words[:3]:
                    self.nodes_text.insert(tk.END, f"  • {w}\n")
                if len(words) > 3:
                    self.nodes_text.insert(tk.END, f"  ... y {len(words)-3} más\n")
                self.nodes_text.insert(tk.END, "\n")

    def on_select_word(self, event):
        if not self.listbox.curselection():
            return
        idx = self.listbox.curselection()[0]
        item = self.listbox.get(idx)
        # Extraer palabra (antes de " (ASCII:")
        word = item.split(" (ASCII:")[0]
        # Extraer definición del item si existe (después del "—")
        if "—" in item:
            definition = item.split("—", 1)[1].strip()
            if definition.endswith("..."):
                # Si es una definición truncada, buscar la completa
                for w, d in self.engine.entries:
                    if w == word:
                        definition = d
                        break
        else:
            # Buscar definición en las entradas
            definition = None
            for w, d in self.engine.entries:
                if w == word:
                    definition = d
                    break
            if not definition:
                definition = "— Definición no encontrada —"
        
        # Mostrar la definición
        self.definition_text.delete("1.0", tk.END)
        self.definition_text.insert(tk.END, definition)

    # -------- Reemplazo de "Exportar a Gephi": dibujar árbol en FreeSimpleGUI --------

    def show_tree_with_freesg(self):
        """Abre una ventana FreeSimpleGUI con el ÁRBOL recorrido en el último DFS."""
        if sg is None:
            messagebox.showerror(
                "FreeSimpleGUI no disponible",
                "No se encontró la librería FreeSimpleGUI.\n\nInstálala con:\n    pip install FreeSimpleGUI"
            )
            return

        if not self.last_visited_nodes:
            messagebox.showwarning("Sin datos", "Primero ejecuta un DFS para tener un árbol a mostrar.")
            return

        # Construir padre e hijos
        edges = self.last_edges or []
        parent = {}
        children = {}
        for u, v in edges:
            parent[v] = u
            children.setdefault(u, []).append(v)

        # Raíz = primer visitado
        root = self.last_visited_nodes[0]
        # BFS para profundidades
        depth = {root: 0}
        order = [root]
        i = 0
        while i < len(order):
            u = order[i]
            for v in children.get(u, []):
                depth[v] = depth[u] + 1
                order.append(v)
            i += 1

        # Agrupar por nivel
        levels = {}
        max_depth = 0
        for n, d in depth.items():
            levels.setdefault(d, []).append(n)
            max_depth = max(max_depth, d)
        for d in levels:
            levels[d] = sorted(levels[d])

        # Ventana y canvas
        sg.theme("LightGrey1")
        W, H = 1000, 700
        g = sg.Graph((W, H), (0, 0), (W, H), background_color="white", key="-G-")
        layout = [[g], [sg.Button("Cerrar")]]
        win = sg.Window("Árbol DFS (FreeSimpleGUI)", layout, finalize=True, resizable=True)

        # Layout con centrado por padre
        y_step = max(80, int(H / (max_depth + 3)))
        y_top = H - 60
        radius = 18
        node_pos = {}

        # Posicionar raíz al centro
        node_pos[root] = (W // 2, y_top)

        # Para cada nivel, reparte a los hijos debajo de su padre
        for d in range(1, max_depth + 1):
            nodes = levels.get(d, [])
            if not nodes:
                continue
            y = y_top - d * y_step

            # Para cada padre del nivel anterior, calcula sus hijos y les asigna un rango horizontal
            prev_nodes = levels.get(d - 1, [])
            for p in prev_nodes:
                kids = children.get(p, [])
                if not kids:
                    continue
                px, _ = node_pos.get(p, (W // 2, y_top))
                # ancho horizontal reservado para este subárbol
                span = max(160, W // (len(prev_nodes) + 1))
                # si el padre no está colocado (raro), lo centramos
                left = px - span // 2
                step = span // (len(kids) + 1)
                for i, child in enumerate(kids, start=1):
                    if child in node_pos:
                        continue
                    x = max(40, min(W - 40, left + i * step))
                    node_pos[child] = (x, y)

        # Dibujar nodos
        for n, (x, y) in node_pos.items():
            g.DrawCircle((x, y), radius, line_width=1)
            g.DrawText(str(n), (x, y))

        # Dibujar aristas (después de tener todas las posiciones)
        for u, vs in children.items():
            for v in vs:
                if u in node_pos and v in node_pos:
                    (x1, y1) = node_pos[u]
                    (x2, y2) = node_pos[v]
                    g.DrawLine((x1, y1 - radius), (x2, y2 + radius), width=1)

        # Camino al "mejor" objetivo encontrado (heurística: último visitado presente en depth)
        found = None
        for n in reversed(self.last_visited_nodes):
            if n in depth:
                found = n
                break
        if found is not None:
            path = [found]
            while path[-1] in parent:
                path.append(parent[path[-1]])
            path.reverse()
            # remarcar
            for i in range(len(path) - 1):
                u, v = path[i], path[i + 1]
                if u in node_pos and v in node_pos:
                    (x1, y1), (x2, y2) = node_pos[u], node_pos[v]
                    g.DrawLine((x1, y1 - radius), (x2, y2 + radius), width=4)

        while True:
            ev, _ = win.read(timeout=100)
            if ev in (sg.WINDOW_CLOSED, "Cerrar"):
                break
        win.close()

    def export_gexf(self):
        """
        Reemplazo de 'Exportar a Gephi': ahora abre una ventana
        FreeSimpleGUI que muestra el ÁRBOL recorrido en el último DFS.
        """
        self.show_tree_with_freesg()


# -------------------- Main --------------------

if __name__ == "__main__":
    BASE_DIR = os.path.dirname(__file__)
    DATA_PATH = os.path.join(BASE_DIR, "data", "diccionario.txt")
    app = DictionaryApp(DATA_PATH)
    app.mainloop()
