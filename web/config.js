// PF Fireworks phone scanner configuration.
// The relay is Supabase Realtime (broadcast only — no tables are read or written).
// The publishable key is designed to be public; it is the same one the TV app ships with.
export const CONFIG = {
  relayUrl: "https://huwcrbkplpudpsfczbyg.supabase.co",
  relayKey: "sb_publishable_exFUL5voOBa-XERzwFLkqg_DKEydcc3",
  // Photo reading (Supabase Edge Function; needs a merchant access code).
  readUrl: "https://huwcrbkplpudpsfczbyg.supabase.co/functions/v1/pf-read-inventory",
  version: "0.4.0",
};
