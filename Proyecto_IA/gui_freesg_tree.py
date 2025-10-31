# -*- coding: utf-8 -*-
"""
DFS de árbol por suma ASCII con visualización en FreeSimpleGUI
--------------------------------------------------------------
Este programa implementa un buscador de palabras basado en su suma ASCII:
- Carga un diccionario desde ./data/diccionario.txt en formato "palabra|definición"
- Construye un árbol (no un grafo) agrupando palabras por su suma ASCII total
- Realiza una búsqueda en profundidad (DFS) desde una palabra inicial hacia un objetivo
- Permite una tolerancia en la búsqueda del objetivo para encontrar sumas cercanas
- Visualiza el árbol de búsqueda en tiempo real y permite interactuar con los nodos
  para ver las palabras y definiciones que tienen esa suma ASCII específica
"""

# Importaciones necesarias:
# - os: para manejo de rutas de archivos
# - unicodedata: para normalizar caracteres (eliminar tildes)
# - defaultdict: diccionario con valor por defecto automático
# - FreeSimpleGUI: biblioteca para la interfaz gráfica
import os
import unicodedata
from collections import defaultdict
import FreeSimpleGUI as sg

# Separador usado en el archivo del diccionario entre palabra y definición
SEPARATOR = "|"

# ====== Parámetros de configuración ======
# Número máximo de hijos por nodo en el árbol (controla la ramificación)
BRANCH_K = 4        # k vecinos más cercanos por nodo

# Configuración de la animación
ANIMATE_DEFAULT = True      # Animación activada por defecto
DELAY_MS_DEFAULT = 150     # Retardo entre pasos de animación en milisegundos

# ====== Funciones de utilidad ======
def _norm(s: str) -> str:
    """
    Normaliza una cadena de texto:
    - Elimina espacios al inicio y final
    - Convierte a minúsculas
    - Elimina tildes y diacríticos
    - Retorna la cadena normalizada
    """
    s = (s or "").strip().lower()
    s = unicodedata.normalize("NFD", s)
    return "".join(ch for ch in s if not unicodedata.combining(ch))

def ascii_sum(s: str) -> int:
    """
    Calcula la suma de los valores ASCII de los caracteres en una cadena.
    Si la cadena es None o vacía, trata como cadena vacía.
    Retorna: La suma total de los valores ASCII
    """
    return sum(ord(ch) for ch in (s or ""))

def load_dictionary(path: str):
    """
    Carga el diccionario desde un archivo de texto.
    Formato esperado: cada línea contiene "palabra|definición"
    
    Args:
        path: Ruta al archivo del diccionario
        
    Returns:
        Lista de tuplas (palabra, definición)
    """
    entries = []
    with open(path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line or SEPARATOR not in line:
                continue
            w, d = line.split(SEPARATOR, 1)
            w = w.strip()
            d = d.strip()
            if w:
                entries.append((w, d))
    return entries

# ====== Motor principal de búsqueda ======
class AsciiTreeEngine:
    """
    Motor principal que gestiona:
    - Indexación de palabras por su suma ASCII
    - Construcción del árbol de búsqueda
    - Algoritmo DFS con k-vecinos más cercanos
    """
    def __init__(self, dict_path: str):
        """
        Inicializa el motor cargando y procesando el diccionario.
        
        Args:
            dict_path: Ruta al archivo del diccionario
            
        Proceso:
        1. Carga el diccionario
        2. Crea índice de palabras por suma ASCII
        3. Mantiene lista ordenada de sumas para búsqueda eficiente
        """
        self.entries = load_dictionary(dict_path)
        self.size = len(self.entries)
        # Índice que mapea suma ASCII -> lista de (palabra, definición)
        self._ascii_index = defaultdict(list)
        for w, d in self.entries:
            self._ascii_index[ascii_sum(_norm(w))].append((w, d))
        # Lista ordenada de todas las sumas ASCII existentes
        self._sorted_sums = sorted(self._ascii_index.keys())

    def children(self, s: int, k: int = BRANCH_K):
        """
        Encuentra los k nodos más cercanos a una suma dada.
        
        Args:
            s: Suma ASCII para la cual buscar vecinos
            k: Número máximo de vecinos a retornar
            
        Returns:
            Lista de hasta k sumas ASCII más cercanas a s,
            ordenadas por distancia absoluta y valor
        """
        cands = [x for x in self._sorted_sums if x != s]
        cands.sort(key=lambda x: (abs(x - s), x))
        return cands[:k]

    def dfs(self, start_s: int, goal_s: int, tolerance: int = 0, max_nodes: int = 3000, stop_on_goal: bool = True):
        """
        Realiza búsqueda en profundidad desde una suma inicial hasta una objetivo.
        
        Args:
            start_s: Suma ASCII inicial
            goal_s: Suma ASCII objetivo
            tolerance: Margen de error permitido para el objetivo
            max_nodes: Límite de nodos a explorar
            stop_on_goal: Si True, detiene al encontrar el primer objetivo
            
        Returns:
            Tupla con:
            - parent_map: Diccionario nodo -> padre
            - visit_order: Lista de tuplas (nodo, profundidad)
            - found: Nodo objetivo encontrado o None
            - log: Registro detallado de la búsqueda
        """
        log = []
        visited = set()
        parent = {}
        order = []

        tgt_lo, tgt_hi = goal_s - tolerance, goal_s + tolerance
        stack = [(start_s, 0)]
        found = None

        log += [
            "═══════════════════════════════════════",
            "   BÚSQUEDA EN PROFUNDIDAD (ÁRBOL)",
            "═══════════════════════════════════════",
            f"Raíz: {start_s}  |  Objetivo: {goal_s}  |  ±{tolerance}",
            f"K hijos: {BRANCH_K}  |  StopOnGoal: {stop_on_goal}",
            ""
        ]

        while stack and len(order) < max_nodes:
            node, depth = stack.pop()
            if node in visited:
                continue
            visited.add(node)
            order.append((node, depth))
            log.append(f"{len(order):03d}. visit {node} (prof {depth}, |Δ|={abs(node-goal_s)})")

            if tgt_lo <= node <= tgt_hi and found is None:
                found = node
                log.append(f"✓ ENCONTRADO dentro del rango: {node} (prof {depth})")
                if stop_on_goal:
                    break

            # DFS: empujar hijos en orden inverso para visitar de menor a mayor primero
            kids = self.children(node, BRANCH_K)
            for k in reversed(kids):
                if k not in visited:
                    parent[k] = node
                    stack.append((k, depth + 1))

        if found is None:
            log.append("× No se encontró un nodo dentro del rango objetivo.")
        return parent, order, found, "\n".join(log)

# ====== Componente visual del árbol ======
class TreeCanvas:
    """
    Gestor de visualización del árbol que:
    - Encapsula un widget Graph de FreeSimpleGUI
    - Maneja el dibujado del árbol por niveles
    - Gestiona la interacción por clicks
    - Mantiene registro de posiciones y elementos gráficos
    """
    def __init__(self, graph: sg.Graph):
        """
        Inicializa el canvas para dibujar el árbol.
        
        Args:
            graph: Widget Graph de FreeSimpleGUI donde dibujar
            
        Atributos:
            g: Referencia al widget Graph
            pos: Diccionario que mapea nodo -> (x,y) en el canvas
            circle_id: Diccionario nodo -> id del círculo dibujado
            edges_drawn: Conjunto de aristas (u,v) ya dibujadas
        """
        self.g = graph
        self.pos = {}             # Mapeo nodo -> posición (x,y)
        self.circle_id = {}       # Mapeo nodo -> ID del círculo
        self.edges_drawn = set()  # Conjunto de aristas dibujadas

    def draw_node(self, node, x, y, r=16):
        """
        Dibuja un nodo del árbol como un círculo con texto.
        
        Args:
            node: Valor del nodo a dibujar
            x, y: Coordenadas en el canvas
            r: Radio del círculo
            
        Nota: Solo dibuja si el nodo no existe previamente
        """
        if node in self.circle_id:
            return
        # Dibuja círculo y texto, guarda referencias
        cid = self.g.DrawCircle((x, y), r, line_width=1)
        self.g.DrawText(str(node), (x, y))
        self.circle_id[node] = cid
        self.pos[node] = (x, y)

    def draw_edge(self, u, v, r=16, width=1):
        """
        Dibuja una arista entre dos nodos del árbol.
        
        Args:
            u, v: Nodos origen y destino
            r: Radio de los nodos (para ajuste de línea)
            width: Grosor de la línea
            
        Notas:
        - Evita dibujar aristas duplicadas
        - Verifica que ambos nodos existan
        - Ajusta puntos de inicio/fin para no tocar círculos
        """
        if (u, v) in self.edges_drawn:
            return
        if u not in self.pos or v not in self.pos:
            return
        # Obtiene posiciones y dibuja línea ajustada al radio
        (x1, y1), (x2, y2) = self.pos[u], self.pos[v]
        self.g.DrawLine((x1, y1 - r), (x2, y2 + r), width=width)
        self.edges_drawn.add((u, v))

    def highlight_path(self, nodes, r=16):
        for i in range(len(nodes) - 1):
            self.draw_edge(nodes[i], nodes[i+1], r=r, width=4)

def build_path(parent_map, found):
    """
    Reconstruye el camino desde la raíz hasta un nodo encontrado.
    
    Args:
        parent_map: Diccionario que mapea nodo -> padre
        found: Nodo objetivo encontrado
        
    Returns:
        Lista de nodos desde la raíz hasta el objetivo,
        o lista vacía si no se encontró objetivo
    """
    if found is None:
        return []
    path = [found]
    while path[-1] in parent_map:
        path.append(parent_map[path[-1]])
    path.reverse()
    return path

def layout():
    """
    Define el diseño de la interfaz gráfica con FreeSimpleGUI.
    
    Returns:
        Layout con dos columnas:
        - Izquierda: Controles y log
        - Derecha: Visualización del árbol
    """
    left = [
        [sg.Text("Texto inicio:"), sg.Input(key="-START-TXT-", size=(18,1)),
         sg.Text("Suma:"), sg.Input(key="-START-", size=(8,1))],
        [sg.Text("Texto objetivo:"), sg.Input(key="-GOAL-TXT-", size=(18,1)),
         sg.Text("Suma:"), sg.Input(key="-GOAL-", size=(8,1))],
        [sg.Text("Tolerancia ±"), sg.Spin([i for i in range(0,501)], initial_value=0, key="-TOL-"),
         sg.Checkbox("Animar", key="-ANIM-", default=ANIMATE_DEFAULT),
         sg.Text("Delay (ms)"),
         sg.Spin([0,50,100,150,200,300,500,800,1000], initial_value=DELAY_MS_DEFAULT, key="-DELAY-"),
         sg.Checkbox("Detener al hallar objetivo", key="-STOP-", default=True)],
        [sg.Button("DFS (Dibujar Árbol)", key="-RUN-"), sg.Button("Limpiar", key="-CLR-"), sg.Button("Salir")],
        [sg.Text("Log de Recorrido:")],
        [sg.Multiline("", key="-LOG-", size=(56,25), autoscroll=True, font=("Consolas",10))]
    ]
    graph = sg.Graph(canvas_size=(1000, 700),
                     graph_bottom_left=(0,0),
                     graph_top_right=(1000,700),
                     background_color="white",
                     enable_events=True,   # importante para clicks
                     key="-GRAPH-")
    return [[sg.Col(left, pad=((8,8),(8,8))), graph]]

def main():
    """
    Función principal que:
    1. Inicializa el motor con el diccionario
    2. Configura y muestra la ventana principal
    3. Maneja el bucle de eventos de la interfaz
    4. Gestiona la interacción del usuario y visualización
    """
    # Configura rutas y carga el diccionario
    BASE = os.path.dirname(__file__)
    DATA = os.path.join(BASE, "data", "diccionario.txt")
    eng = AsciiTreeEngine(DATA)

    # Configura y crea la ventana principal
    sg.theme("LightGrey1")
    win = sg.Window(f"DFS Árbol ASCII (FreeSimpleGUI) — {eng.size} palabras",
                    layout(),
                    finalize=True,
                    resizable=True)
    graph: sg.Graph = win["-GRAPH-"]
    painter = TreeCanvas(graph)

    node_words = eng._ascii_index     # suma -> [(palabra, definición)]
    def update_sums():
        """
        Actualiza las sumas ASCII en la interfaz cuando el usuario
        ingresa o modifica los textos de inicio/objetivo.
        Normaliza los textos y calcula sus sumas automáticamente.
        """
        st = win["-START-TXT-"].get().strip()
        go = win["-GOAL-TXT-"].get().strip()
        if st:
            win["-START-"].update(str(ascii_sum(_norm(st))))
        if go:
            win["-GOAL-"].update(str(ascii_sum(_norm(go))))

    def redraw(parent, order, found, animate, delay_ms):
        """
        Redibuja el árbol completo con animación opcional.
        
        Args:
            parent: Diccionario nodo -> padre
            order: Lista de tuplas (nodo, profundidad) en orden DFS
            found: Nodo objetivo encontrado o None
            animate: Si True, anima el dibujado
            delay_ms: Retardo entre pasos de animación
            
        Proceso:
        1. Limpia el canvas
        2. Calcula niveles del árbol por BFS
        3. Dibuja nodos por niveles
        4. Dibuja aristas padre-hijo
        5. Resalta el camino al objetivo si existe
        """
        graph.Erase()
        painter.__init__(graph)  # reset
        # calcular niveles por BFS desde la raíz (primer visitado)
        if not order:
            return
        root = order[0][0]
        # construir hijos
        children = {}
        for v, p in parent.items():
            children.setdefault(p, []).append(v)
        # BFS para profundidad
        depth = {root: 0}
        q = [root]
        for u, d in order:
            if u not in depth:
                # si no tiene padre registrado, asume raíz o órfano
                depth[u] = 0
        i = 0
        while i < len(q):
            u = q[i]
            for v in children.get(u, []):
                depth[v] = depth[u] + 1
                q.append(v)
            i += 1

        # agrupar por niveles
        levels = {}
        for n, d in depth.items():
            levels.setdefault(d, []).append(n)
        for d in levels:
            levels[d] = sorted(levels[d])

        W, H = 1000, 700
        y_step = 120
        y_top = H - 80
        r = 18

        # dibujar nodos por nivel
        for d in sorted(levels.keys()):
            nodes = levels[d]
            if not nodes:
                continue
            x_step = W // (len(nodes) + 1)
            y = max(60, y_top - d * y_step)
            for idx, n in enumerate(nodes, start=1):
                x = idx * x_step
                painter.draw_node(n, x, y, r)
                if animate:
                    win.refresh()
                    if delay_ms > 0:
                        sg.sleep(delay_ms)

        # dibujar aristas
        for v, p in parent.items():
            painter.draw_edge(p, v, r=r, width=1)
            if animate:
                win.refresh()
                if delay_ms > 0:
                    sg.sleep(delay_ms)

        # resaltar camino
        path = build_path(parent, found)
        if path:
            painter.highlight_path(path, r=r)
            win.refresh()

        return painter, levels

    while True:
        event, values = win.read(timeout=50)
        if event in (sg.WINDOW_CLOSED, "Salir"):
            break

        if event in ("-START-TXT-", "-GOAL-TXT-"):
            update_sums()

        if event == "-CLR-":
            graph.Erase()
            painter = TreeCanvas(graph)
            win["-LOG-"].update("")

        if event == "-RUN-":
            # entradas
            start_s = values["-START-"].strip()
            goal_s  = values["-GOAL-"].strip()
            tol     = int(values["-TOL-"])
            stop    = bool(values["-STOP-"])
            if not start_s and values["-START-TXT-"].strip():
                start_s = ascii_sum(_norm(values["-START-TXT-"].strip()))
            else:
                try:
                    start_s = int(start_s)
                except:
                    sg.popup_error("Debes ingresar Suma ASCII de inicio o Texto inicio válido.")
                    continue

            if not goal_s and values["-GOAL-TXT-"].strip():
                goal_s = ascii_sum(_norm(values["-GOAL-TXT-"].strip()))
            else:
                try:
                    goal_s = int(goal_s)
                except:
                    sg.popup_error("Debes ingresar Suma ASCII objetivo o Texto objetivo válido.")
                    continue

            parent, order, found, logtxt = eng.dfs(start_s, goal_s, tol, stop_on_goal=stop)
            animate = bool(values["-ANIM-"])
            delay_ms = int(values["-DELAY-"])
            redraw(parent, order, found, animate, delay_ms)
            win["-LOG-"].update(logtxt)

        # --- Click en un nodo: mostrar palabras y definiciones ---
        if event == "-GRAPH-" and values["-GRAPH-"]:
            x, y = values["-GRAPH-"]
            figs = graph.get_figures_at_location((x, y))
            clicked_node = None
            # buscar el primer nodo cuyo círculo esté en 'figs'
            for n, cid in painter.circle_id.items():
                if cid in figs:
                    clicked_node = n
                    break
            if clicked_node is not None:
                pairs = node_words.get(clicked_node, [])
                if not pairs:
                    sg.popup(f"Nodo {clicked_node}", "Sin palabras en este nodo.")
                else:
                    lines = [f"{w} — {d}" for (w, d) in pairs[:20]]
                    if len(pairs) > 20:
                        lines.append(f"... y {len(pairs)-20} más")
                    sg.popup_scrolled(f"Palabras en nodo {clicked_node}",
                                      "\n\n".join(lines), size=(80, 20))

    win.close()

if __name__ == "__main__":
    main()
