import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";
import { API_BASE_URL } from "@/config/site";
import { submitGuestInquiry, type InquiryReceipt } from "./api";

const payload = {
  name: "Jane Doe",
  email: "jane@example.com",
  phone: "+255 712 345 678",
  serviceSlug: "web-development",
  message: "We need a website for our company.",
};

const okResponse = (body: unknown) =>
  new Response(JSON.stringify(body), {
    status: 201,
    headers: { "content-type": "application/json" },
  });

describe("API base URL configuration", () => {
  const original = process.env.NEXT_PUBLIC_API_BASE_URL;

  afterEach(() => {
    vi.resetModules();
    if (original === undefined) {
      delete process.env.NEXT_PUBLIC_API_BASE_URL;
    } else {
      process.env.NEXT_PUBLIC_API_BASE_URL = original;
    }
  });

  it("falls back to http://localhost:8080 when the env var is unset", async () => {
    delete process.env.NEXT_PUBLIC_API_BASE_URL;
    vi.resetModules();
    const { API_BASE_URL: base } = await import("@/config/site");
    expect(base).toBe("http://localhost:8080");
  });

  it("uses a custom API base URL from the environment", async () => {
    process.env.NEXT_PUBLIC_API_BASE_URL = "http://custom-backend:9090";
    vi.resetModules();
    const { API_BASE_URL: base } = await import("@/config/site");
    expect(base).toBe("http://custom-backend:9090");
  });

  it("is a non-empty, well-formed URL without a trailing slash", () => {
    expect(API_BASE_URL).toBe("http://localhost:8080");
    expect(() => new URL(API_BASE_URL)).not.toThrow();
    expect(API_BASE_URL).not.toMatch(/\/$/);
  });
});

describe("submitGuestInquiry", () => {
  let fetchMock: ReturnType<typeof vi.fn>;

  beforeEach(() => {
    fetchMock = vi.fn();
    vi.spyOn(globalThis, "fetch").mockImplementation(fetchMock as unknown as typeof fetch);
  });

  afterEach(() => {
    vi.restoreAllMocks();
  });

  it("posts the inquiry payload to /api/v1/inquiries on the configured backend", async () => {
    fetchMock.mockResolvedValue(
      okResponse({ success: true, data: { id: "c5a1", status: "NEW", createdAt: "2024-01-01T00:00:00Z" } }),
    );
    const result: InquiryReceipt = await submitGuestInquiry(payload);

    expect(fetchMock).toHaveBeenCalledTimes(1);
    const [url, init] = fetchMock.mock.calls[0];
    expect(url).toBe("http://localhost:8080/api/v1/inquiries");
    expect(init.method).toBe("POST");
    expect(init.headers).toMatchObject({ "Content-Type": "application/json" });
    expect(JSON.parse(init.body as string)).toEqual(payload);
    expect(result).toEqual({ id: "c5a1", status: "NEW", createdAt: "2024-01-01T00:00:00Z" });
  });

  it("does not duplicate the /api/v1 prefix", async () => {
    fetchMock.mockResolvedValue(okResponse({ success: true, data: { id: "x", status: "NEW", createdAt: "t" } }));
    await submitGuestInquiry(payload);
    const [url] = fetchMock.mock.calls[0];
    expect(url.split("/api/v1").length - 1).toBe(1);
    expect(url).not.toContain("//api/v1");
  });

  it("uses a custom API base URL from the environment", async () => {
    const original = process.env.NEXT_PUBLIC_API_BASE_URL;
    process.env.NEXT_PUBLIC_API_BASE_URL = "http://custom-backend:9090";
    vi.resetModules();
    // Re-import after resetting modules so api.ts picks up the new base URL.
    const { submitGuestInquiry: customSubmit } = await import("./api");
    fetchMock.mockResolvedValue(okResponse({ success: true, data: { id: "x", status: "NEW", createdAt: "t" } }));
    await customSubmit(payload);
    const [url] = fetchMock.mock.calls[0];
    expect(url).toBe("http://custom-backend:9090/api/v1/inquiries");

    vi.resetModules();
    if (original === undefined) {
      delete process.env.NEXT_PUBLIC_API_BASE_URL;
    } else {
      process.env.NEXT_PUBLIC_API_BASE_URL = original;
    }
  });

  it("throws a meaningful error on API failure and does not report success", async () => {
    fetchMock.mockResolvedValue(
      new Response(
        JSON.stringify({ success: false, code: "VALIDATION_ERROR", message: "Invalid email address.", timestamp: "t" }),
        { status: 400, headers: { "content-type": "application/json" } },
      ),
    );
    await expect(submitGuestInquiry(payload)).rejects.toThrow(
      /Please check the highlighted details/,
    );
  });

  it("throws a network error when the backend is unreachable", async () => {
    fetchMock.mockRejectedValue(new TypeError("failed to fetch"));
    await expect(submitGuestInquiry(payload)).rejects.toThrow(/could not reach our server/i);
  });

  it("reports a generic failure message when the backend returns an unreadable error", async () => {
    fetchMock.mockResolvedValue(new Response(null, { status: 502 }));
    await expect(submitGuestInquiry(payload)).rejects.toThrow();
  });
});
