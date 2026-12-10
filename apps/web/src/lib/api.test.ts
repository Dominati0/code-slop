import { describe, expect, it, vi } from "vitest";
import { analyzeSource, ApiError, getHealth } from "./api";

const respond = (body: unknown, status = 200) =>
  vi.fn(async () => new Response(JSON.stringify(body), { status })) as unknown as typeof fetch;

describe("api client", () => {
  it("returns the parsed health payload", async () => {
    const payload = { status: "ok", api_version: "0.1", engine_version: "0.1", supported_languages: ["python"] };
    await expect(getHealth(respond(payload))).resolves.toEqual(payload);
  });

  it("posts source, filename and language to /analyze", async () => {
    const fetchMock = respond({ parsed: true });
    await analyzeSource("x = 1\n", "a.py", "python", fetchMock);
    const [url, init] = (fetchMock as unknown as ReturnType<typeof vi.fn>).mock.calls[0];
    expect(url).toBe("/api/v1/analyze");
    expect(init.method).toBe("POST");
    expect(JSON.parse(init.body)).toEqual({ source: "x = 1\n", filename: "a.py", language: "python" });
  });

  it("sends the chosen language", async () => {
    const fetchMock = respond({ parsed: true });
    await analyzeSource("let x = 1;\n", null, "typescript", fetchMock);
    const [, init] = (fetchMock as unknown as ReturnType<typeof vi.fn>).mock.calls[0];
    expect(JSON.parse(init.body).language).toBe("typescript");
  });

  it("surfaces the API's error detail", async () => {
    await expect(analyzeSource("x", null, "python", respond({ detail: "Source is too big." }, 413))).rejects.toMatchObject({
      status: 413,
      message: "Source is too big.",
    });
  });

  it("explains rate limiting", async () => {
    await expect(analyzeSource("x", null, "python", respond({}, 429))).rejects.toThrow(/Too many requests/);
  });

  it("raises ApiError when the network fails", async () => {
    const offline = (async () => {
      throw new TypeError("Failed to fetch");
    }) as typeof fetch;
    await expect(getHealth(offline)).rejects.toBeInstanceOf(ApiError);
  });
});
