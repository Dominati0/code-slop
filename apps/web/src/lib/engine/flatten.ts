// Flattens a web-tree-sitter tree into plain arrays in one cursor pass, so Python (Pyodide) can rebuild
// it without thousands of calls across the JS/Python boundary. The format is documented in
// apps/web/engine/codeslop_browser.py and mirrored by its py-tree-sitter check (check_shim.py).
import type { Tree } from "web-tree-sitter";

export const FLAG_NAMED = 1;
export const FLAG_MISSING = 2;
const NODE_INTS = 8;

export interface FlatTree {
  types: string[];
  fields: string[];
  ints: Int32Array;
}

export function flatten(tree: Tree): FlatTree {
  const types = new Map<string, number>();
  const fields = new Map<string, number>();
  const ints: number[] = [];
  const parents: number[] = [-1];
  const cursor = tree.walk();
  let count = 0;
  const intern = (map: Map<string, number>, key: string) => {
    let id = map.get(key);
    if (id === undefined) {
      id = map.size;
      map.set(key, id);
    }
    return id;
  };
  try {
    for (;;) {
      const field = cursor.currentFieldName;
      ints.push(
        intern(types, cursor.nodeType),
        (cursor.nodeIsNamed ? FLAG_NAMED : 0) | (cursor.nodeIsMissing ? FLAG_MISSING : 0),
        cursor.startIndex,
        cursor.endIndex,
        cursor.startPosition.row,
        cursor.endPosition.row,
        parents[parents.length - 1],
        field ? intern(fields, field) : -1,
      );
      const index = count++;
      if (cursor.gotoFirstChild()) {
        parents.push(index);
        continue;
      }
      while (!cursor.gotoNextSibling()) {
        if (!cursor.gotoParent()) {
          return { types: [...types.keys()], fields: [...fields.keys()], ints: Int32Array.from(ints) };
        }
        parents.pop();
      }
    }
  } finally {
    cursor.delete();
  }
}

export { NODE_INTS };
