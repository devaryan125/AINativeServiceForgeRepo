import argparse


def nonnegative_int(value):
    number = int(value)
    if number < 0:
        raise argparse.ArgumentTypeError("must be non-negative")
    return number


def main():
    parser = argparse.ArgumentParser(description="Estimate six-step refund-agent token costs.")
    parser.add_argument("--system-chars", type=nonnegative_int, default=900)
    parser.add_argument("--kb-chars", type=nonnegative_int, default=5000)
    parser.add_argument("--ticket-chars", type=nonnegative_int, default=300)
    parser.add_argument("--tickets-per-day", type=nonnegative_int, default=8000)
    args = parser.parse_args()

    system, kb, ticket = (n / 4 for n in (args.system_chars, args.kb_chars, args.ticket_chars))
    current = kb + ticket
    output_per_step, summary = 150, 150
    naive = [system + step * current + (step - 1) * output_per_step for step in range(1, 7)]
    optimized = [naive[0], naive[1]] + [system + current + summary] * 4
    output = output_per_step * 6

    print(f"System={system:g}, KB={kb:g}, ticket={ticket:g} tokens; one step={naive[0]:g}")
    print("Step  Naive input  Compressed input")
    for step, (raw, compact) in enumerate(zip(naive, optimized), start=1):
        print(f"{step:>4}  {raw:>11g}  {compact:>16g}")
    for name, inputs in (("Naive", sum(naive)), ("Compressed", sum(optimized))):
        input_cost = inputs * args.tickets_per_day * 3 / 1_000_000
        output_cost = output * args.tickets_per_day * 15 / 1_000_000
        print(f"{name}: {inputs:g} input + {output} output tokens/ticket; "
              f"daily input ${input_cost:.2f} + output ${output_cost:.2f} = ${input_cost + output_cost:.2f}")
    print(f"Input reduction: {(1 - sum(optimized) / sum(naive)) * 100:.2f}%"
          if sum(naive) else "Input reduction: undefined (zero baseline)")


if __name__ == "__main__":
    main()
