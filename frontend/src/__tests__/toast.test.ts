import { describe, it, expect, beforeEach } from "vitest";
import { useToastStore, toast } from "../stores/use-toast";

describe("Toast Store", () => {
  beforeEach(() => {
    useToastStore.setState({ toasts: [] });
  });

  it("adds and removes toasts successfully", () => {
    expect(useToastStore.getState().toasts).toHaveLength(0);

    toast.success("Success Title", "Success Description");
    const toasts = useToastStore.getState().toasts;
    expect(toasts).toHaveLength(1);
    expect(toasts[0].title).toBe("Success Title");
    expect(toasts[0].type).toBe("success");

    useToastStore.getState().removeToast(toasts[0].id);
    expect(useToastStore.getState().toasts).toHaveLength(0);
  });
});

