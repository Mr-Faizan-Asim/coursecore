import { AxiosError, AxiosHeaders } from "axios";
import { describe, expect, it } from "vitest";

import { errorMessage, fieldErrors, tokens } from "../lib/api";

function apiError(status: number, data: unknown) {
  const error = new AxiosError("Request failed");
  error.response = { status, data, statusText: "", headers: {}, config: { headers: new AxiosHeaders() } };
  return error;
}

describe("api helpers", () => {
  it("reads the backend error envelope", () => {
    const error = apiError(400, { error: { message: "This course is full.", fields: { email: ["Taken"] } } });
    expect(errorMessage(error)).toBe("This course is full.");
    expect(fieldErrors(error)).toEqual({ email: "Taken" });
  });

  it("explains network failures", () => {
    expect(errorMessage(new AxiosError("Network Error"))).toMatch(/Can't reach the server/);
    expect(errorMessage("weird")).toBe("Something went wrong. Try again.");
  });

  it("stores and clears tokens", () => {
    tokens.set("a", "r");
    expect(tokens.access).toBe("a");
    expect(window.localStorage.getItem("coursecore.refresh")).toBe("r");
    tokens.clear();
    expect(tokens.access).toBeNull();
  });
});
