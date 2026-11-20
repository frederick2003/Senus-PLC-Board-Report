import type { RequestHandler } from "msw";

/** Default network handlers shared by all tests; tests add their own with `server.use`. */
export const defaultHandlers: RequestHandler[] = [];
