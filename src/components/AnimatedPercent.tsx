import { useAnimatedNumber } from "@/hooks/use-animated-number";
import { percent } from "@/lib/risk";

/** A percentage that counts smoothly to its new value. */
export function AnimatedPercent({ value }: { value: number }) {
  return <>{percent(useAnimatedNumber(value))}</>;
}
