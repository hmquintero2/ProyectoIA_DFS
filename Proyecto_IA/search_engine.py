# -*- coding: utf-8 -*-
from __future__ import annotations  # Permite usar anotaciones de tipo forward references
from dataclasses import dataclass, field  # Para crear clases de datos con menos código repetitivo
from typing import Dict, List, Tuple  # Tipos para anotaciones
import unicodedata, os  # Para normalización de texto y operaciones de archivo

# Separador usado en el archivo de diccionario para separar palabras de definiciones
SEPARATOR = "|"

def _norm(s: str) -> str:
    """normaliza: minúsculas + sin tildes + trim"""
    s = (s or "").strip().lower()
    s = unicodedata.normalize("NFD", s)
    return "".join(ch for ch in s if not unicodedata.combining(ch))

@dataclass
class TrieNode:
    # Diccionario que almacena los nodos hijos, donde la clave es el carácter y el valor es otro TrieNode
    children: Dict[str, "TrieNode"] = field(default_factory=dict)
    # Indica si este nodo representa el final de una palabra en el trie
    is_end: bool = False

class DictionaryEngine:
    """
    Motor de diccionario que utiliza un árbol Trie para búsquedas eficientes por prefijo.
    Mantiene índices para mapear entre formas originales y normalizadas de las palabras.
    """
    def __init__(self, txt_path: str):
        self.txt_path = txt_path  # Ruta al archivo de diccionario
        self.root = TrieNode()    # Raíz del árbol Trie
        self.size = 0             # Número de palabras únicas normalizadas
        # Diccionario que mapea palabras originales a sus definiciones
        self._index: Dict[str, str] = {}
        # Diccionario que mapea palabras normalizadas a sus formas originales
        self._norm_to_originals: Dict[str, List[str]] = {}
        self.load_from_txt(self.txt_path)

    # ---------------- CARGA ----------------
    def load_from_txt(self, path: str) -> None:
        self.root = TrieNode()
        self._index.clear()
        self._norm_to_originals.clear()
        self.size = 0

        abs_path = os.path.abspath(path)
        if not os.path.exists(abs_path):
            # si no existe, no hay datos que cargar (size=0)
            return

        # Lee tolerando BOM; cada línea debe ser "palabra|definición"
        with open(abs_path, "r", encoding="utf-8-sig") as f:
            for line in f:
                raw = line.rstrip("\n\r")
                if not raw or SEPARATOR not in raw:
                    continue
                word, definition = raw.split(SEPARATOR, 1)
                word = word.strip()
                definition = definition.strip()
                if word:
                    self._insert_in_memory(word, definition)

        self.size = len(self._norm_to_originals)

    # ---------------- INSERCIÓN EN MEMORIA (SOLO PARA CARGA) ----------------
    def _insert_in_memory(self, word: str, definition: str) -> None:
        orig = word.strip()
        norm = _norm(orig)

        # TRIE por forma normalizada
        node = self.root
        for ch in norm:
            if ch not in node.children:
                node.children[ch] = TrieNode()
            node = node.children[ch]
        if not node.is_end:
            node.is_end = True

        # índices
        self._index[orig] = definition.strip()
        bucket = self._norm_to_originals.setdefault(norm, [])
        if orig not in bucket:
            bucket.append(orig)

    # ---------------- BÚSQUEDA POR PREFIJO (DFS) ----------------
    def search_prefix_dfs(self, prefix: str, limit: int = 50) -> List[Tuple[str, str]]:
        """
        Busca palabras que comienzan con el prefijo dado utilizando Depth-First Search (DFS).
        Args:
            prefix: Prefijo a buscar
            limit: Número máximo de resultados a devolver (default 50)
        Returns:
            Lista de tuplas (palabra_original, definición)
        """
        # Normalizar el prefijo (minúsculas, sin tildes)
        prefix_norm = _norm(prefix)
        
        # Navegar en el trie hasta encontrar el nodo que corresponde al prefijo
        node = self.root
        for ch in prefix_norm:
            if ch not in node.children:
                return []  # Prefijo no encontrado
            node = node.children[ch]

        # Inicialización de estructuras para la búsqueda
        results: List[Tuple[str, str]] = []  # Lista de resultados (palabra, definición)
        seen: set = set()                    # Conjunto para evitar duplicados
        stack: List[Tuple[TrieNode, str]] = [(node, prefix_norm)]  # Pila para DFS

        # Búsqueda en profundidad iterativa usando pila (LIFO - Last In First Out)
        while stack and len(results) < limit:
            # Obtener el siguiente nodo y la palabra formada hasta ahora
            curr, word_so_far = stack.pop()
            
            # Si es final de palabra, agregar al resultado
            if curr.is_end:
                # Obtener todas las formas originales de la palabra normalizada
                originals = self._norm_to_originals.get(word_so_far, [])
                for orig in originals:
                    if orig not in seen:
                        results.append((orig, self._index[orig]))
                        seen.add(orig)
                        if len(results) >= limit:
                            break
            # explorar hijos (orden inverso solo para determinismo)
            for ch in sorted(curr.children.keys(), reverse=True):
                stack.append((curr.children[ch], word_so_far + ch))
        return results


# ------------------- CLI (Command Line Interface) mínimo -------------------
if __name__ == "__main__":
    # Construir la ruta al archivo de diccionario relativa a este script
    data_path = os.path.join(os.path.dirname(__file__), "data", "diccionario.txt")
    # Crear una instancia del motor de búsqueda
    eng = DictionaryEngine(data_path)
    print(f"Diccionario cargado: {eng.size} entradas")  # Mostrar número de palabras cargadas

    while True:
        cmd = input("\n[1] Buscar por prefijo  [0] Salir > ").strip()
        if cmd == "1":
            p = input("Prefijo: ")
            res = eng.search_prefix_dfs(p, limit=30)
            if not res:
                print("Sin resultados.")
            else:
                for w, d in res:
                    print(f"- {w}: {d}")
        elif cmd == "0":
            break
        else:
            print("Opción inválida.")
