import type { Tone } from "@/components/ui/status-word";
import type { Schemas } from "@/lib/api/client";

export const STATUS_TONES: Record<Schemas["ConversationStatus"], Tone> = {
  with_agent: "calm",
  with_staff: "attention",
  closed: "calm",
};
