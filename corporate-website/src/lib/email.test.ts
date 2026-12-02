import { describe, expect, it } from "vitest";
import { buildInquiryEmailBody, getServiceTitle } from "./email";

describe("getServiceTitle", () => {
  it("maps known service slugs to their titles", () => {
    expect(getServiceTitle("web-development")).toBe("Web Development");
    expect(getServiceTitle("cybersecurity")).toBe("Cybersecurity");
    expect(getServiceTitle("it-support")).toBe("IT Support");
  });

  it("falls back to a generic title for unknown slugs", () => {
    expect(getServiceTitle("")).toBe("Service request");
    expect(getServiceTitle("time-travel")).toBe("Service request");
  });
});

describe("buildInquiryEmailBody", () => {
  const base = {
    name: "Jane Doe",
    email: "jane@example.com",
    phone: "+255 712 345 678",
    service: "web-development",
    message: "We need a website for our company.",
  };

  it("includes name, email, phone, service and message", () => {
    const body = buildInquiryEmailBody(base);
    expect(body).toContain("Name: Jane Doe");
    expect(body).toContain("Email: jane@example.com");
    expect(body).toContain("Phone: +255 712 345 678");
    expect(body).toContain("Web Development: web-development");
    expect(body).toContain("We need a website for our company.");
  });

  it("omits the phone line when no phone is provided", () => {
    const body = buildInquiryEmailBody({ ...base, phone: "" });
    expect(body).not.toContain("Phone:");
    expect(body).toContain("Name: Jane Doe");
  });

  it("trims values", () => {
    const body = buildInquiryEmailBody({
      ...base,
      name: "  Jane Doe  ",
      email: "  jane@example.com  ",
      message: "  We need a website.  ",
    });
    expect(body).toContain("Name: Jane Doe");
    expect(body).toContain("Email: jane@example.com");
    expect(body).toContain("We need a website.");
    expect(body).not.toContain("  Jane");
  });
});
