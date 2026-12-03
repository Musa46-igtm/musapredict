import express, { type Express } from "express";
import cors from "cors";
import path from "node:path";
import pinoHttp from "pino-http";
import router from "./routes";
import { logger } from "./lib/logger";

const app: Express = express();

app.use(
  pinoHttp({
    logger,
    serializers: {
      req(req: { id?: string; method?: string; url?: string }) {
        return { id: req.id, method: req.method, url: req.url?.split("?")[0] };
      },
      res(res: { statusCode?: number }) {
        return { statusCode: res.statusCode };
      },
    },
  }),
);
app.use(cors({ origin: true }));
app.use(express.json());
app.use(express.urlencoded({ extended: true }));

app.use("/api", router);

const staticRoot = path.resolve(process.cwd(), "artifacts/oracle-x/dist/public");
app.use(express.static(staticRoot, { index: "index.html" }));
app.use((req, res, next) => {
  if (req.method === "GET" && !req.path.startsWith("/api/") && req.accepts("html")) {
    res.sendFile(path.join(staticRoot, "index.html"));
    return;
  }
  next();
});

export default app;
