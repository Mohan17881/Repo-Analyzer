export function buildTree({ contents = [], folder_structure = [] }) {
  const types = new Map(contents.map((c) => [c.path, c.type]));
  const root = { kids: new Map() };
  for (const path of new Set([...folder_structure, ...types.keys()])) {
    let parent = root;
    for (const name of path.split("/")) {
      const key = parent.path ? parent.path + "/" + name : name;
      if (!parent.kids.has(name))
        parent.kids.set(name, {
          name,
          path: key,
          type: types.get(key),
          kids: new Map(),
        });
      parent = parent.kids.get(name);
    }
  }
  return root;
}
