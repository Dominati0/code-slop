import express from "express";

export function createRouter(store: Map<string, string>) {
  const router = express.Router();

  router.get("/items/:id", (req, res) => {
    const item = store.get(req.params.id);
    if (item === undefined) {
      res.status(404).end();
      return;
    }
    res.json(item);
  });

  router.post("/items", (req, res) => {
    store.set(req.body.id, req.body.value);
    res.status(201).end();
  });

  return router;
}
