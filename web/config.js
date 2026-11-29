// PF Fireworks phone scanner configuration.
// The relay is Supabase Realtime broadcast; scans are looked up in the shared catalogue (read-only).
// The publishable key is designed to be public; it is the same one the TV app ships with.
export const CONFIG = {
  relayUrl: "https://huwcrbkplpudpsfczbyg.supabase.co",
  relayKey: "sb_publishable_exFUL5voOBa-XERzwFLkqg_DKEydcc3",
  // Photo reading (Supabase Edge Function; needs a merchant access code).
  readUrl: "https://huwcrbkplpudpsfczbyg.supabase.co/functions/v1/pf-read-inventory",
  // The shared product catalogue every store looks scans up in (read-only, public key).
  catalogUrl: "https://huwcrbkplpudpsfczbyg.supabase.co/rest/v1/rpc/pf_lookup",
  // The same catalogue as one file the phone keeps, so scans need no request at all.
  catalogFileUrl: "https://huwcrbkplpudpsfczbyg.supabase.co/storage/v1/object/public/pf-catalog/catalog.json",
  version: "0.5.0",
};
