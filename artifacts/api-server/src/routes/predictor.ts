import { Router, type IRouter } from "express";
import { logger } from "../lib/logger";

const router: IRouter = Router();

const PYTHON_URL = process.env.PYTHON_URL || `http://localhost:${process.env.PYTHON_PORT || "8001"}`;

async function proxyToPython(path: string, options: RequestInit = {}) {
  const url = `${PYTHON_URL}${path}`;
  const response = await fetch(url, options);
  const contentType = response.headers.get("content-type") || "";
  const data = contentType.includes("application/json")
    ? await response.json()
    : { error: "predictor_invalid_response", message: "The prediction service returned an invalid response." };
  return { status: response.status, data };
}

router.get("/leagues", async (req, res) => {
  try {
    const { status, data } = await proxyToPython("/leagues");
    res.status(status).json(data);
  } catch (err) {
    req.log.error({ err }, "Failed to reach Python predictor service");
    res.status(503).json({ error: "service_unavailable", message: "Predictor service is starting up, please try again in a moment." });
  }
});

router.get("/teams", async (req, res) => {
  try {
    const league = req.query.league as string;
    const { status, data } = await proxyToPython(`/teams?league=${encodeURIComponent(league || "")}`);
    res.status(status).json(data);
  } catch (err) {
    req.log.error({ err }, "Failed to reach Python predictor service");
    res.status(503).json({ error: "service_unavailable", message: "Predictor service is starting up, please try again in a moment." });
  }
});

router.get("/table", async (req, res) => {
  try {
    const league = req.query.league as string;
    const { status, data } = await proxyToPython(`/table?league=${encodeURIComponent(league || "")}`);
    res.status(status).json(data);
  } catch (err) {
    req.log.error({ err }, "Failed to reach Python predictor service");
    res.status(503).json({ error: "service_unavailable", message: "Standings are temporarily unavailable." });
  }
});

router.get("/team-news", async (req, res) => {
  const params = new URLSearchParams();
  for (const key of ["league", "date", "home", "away"]) {
    const value = req.query[key];
    if (typeof value === "string") params.set(key, value);
  }
  try {
    const { status, data } = await proxyToPython(`/team-news?${params}`);
    res.status(status).json(data);
  } catch (err) {
    req.log.error({ err }, "Failed to reach team news service");
    res.status(503).json({ status: "provider_unavailable" });
  }
});

router.post("/predict", async (req, res) => {
  try {
    const { status, data } = await proxyToPython("/predict", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(req.body),
    });
    res.status(status).json(data);
  } catch (err) {
    req.log.error({ err }, "Failed to reach Python predictor service");
    res.status(503).json({ error: "service_unavailable", message: "Predictor service is starting up, please try again in a moment." });
  }
});

export default router;
