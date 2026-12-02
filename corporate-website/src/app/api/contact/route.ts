import { InquiryValues } from "@/lib/inquiry";
import { submitGuestInquiry } from "@/lib/api";
import { validateInquiry, toGuestInquiryPayload } from "@/lib/inquiry";

export async function POST(request: Request) {
  const formData = await request.formData();

  // Extract form values
  const rawValues: InquiryValues = {
    name: formData.get("name") as string,
    email: formData.get("email") as string,
    phone: formData.get("phone") as string,
    service: formData.get("service") as string,
    message: formData.get("message") as string,
  };

  // Validate
  const errors = validateInquiry(rawValues);
  if (Object.keys(errors).length > 0) {
    return new Response(
      JSON.stringify({ success: false, errors }),
      { headers: { "Content-Type": "application/json" }, status: 400 }
    );
  }

  // Submit to the backend. The backend persists the inquiry and sends the notification
  // e-mail exactly once (single source of truth); this route does not send e-mail itself
  // to avoid duplicate notifications.
  try {
    await submitGuestInquiry(toGuestInquiryPayload(rawValues));
    return new Response(
      JSON.stringify({ success: true, type: "backend" }),
      { headers: { "Content-Type": "application/json" }, status: 200 }
    );
  } catch (backendError) {
    console.error("Backend inquiry submission failed:", backendError);
    return new Response(
      JSON.stringify({ success: false, error: "We could not send your request. Please try again." }),
      { headers: { "Content-Type": "application/json" }, status: 500 }
    );
  }
}
