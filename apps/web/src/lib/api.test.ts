import { describe, expect, it } from "vitest";
import { ApiError, getHealth } from "./api";

const ok = (body: unknown) => (async () => new Response(JSON.stringify(body), { status: 200 })) as typeof fetch;

describe("getHealth", () => {
  it("returns the parsed health payload", async () => {
    const payload = { status: "ok", api_version: "0.1", engine_version: "0.1", supported_languages: ["python"] };
    await expect(getHealth(ok(payload))).resolves.toEqual(payload);
  });

  it("raises ApiError with the status code on HTTP errors", async () => {
    const failing = (async () => new Response("", { status: 503 })) as typeof fetch;
    await expect(getHealth(failing)).rejects.toMatchObject({ name: "ApiError", status: 503 });
  });

  it("raises ApiError when the network fails", async () => {
    const offline = (async () => {
      throw new TypeError("Failed to fetch");
    }) as typeof fetch;
    await expect(getHealth(offline)).rejects.toBeInstanceOf(ApiError);
  });
});
