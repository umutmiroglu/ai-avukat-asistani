import { render } from "@testing-library/react";
import { Ikon } from "../icons";

test("Ikon bilinen bir ad için svg render eder", () => {
    const { container } = render(<Ikon name="check" />);
    expect(container.querySelector("svg")).not.toBeNull();
});

test("Ikon bilinmeyen ad için çökmez (fallback)", () => {
    // @ts-expect-error — bilinmeyen ad testi
    const { container } = render(<Ikon name="___yok___" />);
    expect(container.querySelector("svg")).not.toBeNull();
});
