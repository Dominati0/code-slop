import express from "express";

export function createRouter(store: Map<string, string>) {
  const router = express.Router();

  router.get("/items/:id", (req, res) => {
    const item = store.get(req.params.id);
    // ...existing code...
    res.json(item);
  });

  router.post("/items", (req, res) => {
    // ... same as before
    res.status(201).end();
  });

  // ... other routes ...

  return router;
}
