# Control-logic training families

The owner decided on 4 Dec to add three control-logic training families (traffic, vending, handshake), and on 6 Dec
six more (rrarb, lockarb, syncfifo, lifo, fourphase, pwm). Half the official set is control logic (randfsm, seqdetect,
debounce), and training had none. Each family below computes its own operation in `operations.json` (split `train`),
except syncfifo, which joins the existing train operation `fifo_flags`. None of these operations is in eval, dev or
val.

How they are built (`vgen/ctrl.py`): the parameters define an explicit Moore machine, with a next state for every
input word, an output word per state and reset to S0. The spec describes the behaviour in words and one worked
example, never as a table. The reference is that table as RTL behind a wrapper with named ports; it is used only for
the checks and is never shown to a model. The six families added on 6 Dec merge equivalent states first
(`ctrl.minimal`), so no planted bug only moves an edge or the reset between two states that behave alike.

Each item passes every check that other items pass:

- the reference passes its bench;
- constant and undriven designs earn nothing;
- at least 5 of 7 planted bugs are caught;
- the required bugs are caught:
  - an asynchronous reset;
  - swapped equal-width outputs, or the swapped bit halves of a single multi-bit output;
  - every single-destination table substitution that changes behaviour (all are replayed exactly in Python; 6 per
    item also run in Icarus).

`funcdedupe.py` compares every reference with every eval, dev and val reference by simulation, allowing port renaming
and reordering; its fsm layer reads the Moore table of every control family (`TABLE_FAMILIES`).

## traffic: operation `timed_phase_controller`

- Ports:
  - inputs `clk`, `rst` or `rst_n`, and a 1-bit request (`req`, `ped`, `sensor` or `walk`);
  - output: the light, 3-bit one-hot (green 001, yellow 010, red 100) or a 2-bit code (green 01, yellow 10,
    red 00).
- Parameters:
  - green and red lengths: 2-5 cycles in train, 6-8 in the eval-params region;
  - yellow length: 1-3 cycles;
  - request mode: `early` (a request in green ends it now) or `hold` (a request at green's last edge holds green);
  - starting phase after reset: red or green;
  - light encoding;
  - reset polarity.
- How it differs:
  - **randfsm**: there is no state table. The model must derive the machine from durations and a request rule. The
    machine has 5-13 states in train and 13-19 in the eval-params region, arranged as three timed phases, with
    outputs grouped by phase, not drawn at random.
  - **seqdetect**: it matches no input pattern. Its output is a phase indicator that runs freely without input.
  - **debounce**: it has no input-stability counting. Time passes regardless of the input, and the input only
    shortens or holds one phase.

## vending: operation `credit_vending`

- Ports:
  - inputs `clk`, `rst` or `rst_n`, and a 2-bit coin code (0 none, then three coin values);
  - outputs: a 1-bit vend pulse, plus either the change returned (`change` mode) or the credit held (`keep` mode).
- Parameters:
  - price: 3-7 and 11-15 in train, 8-10 in the eval-params region;
  - coin set: values 1, 2, 5 or 1, 2, 3 (both regions), or 1, 2, 4, or 1, 3, 5, or 2, 3, 5 (train only);
  - excess rule: `change` returns it in the sale cycle; `keep` keeps it as credit;
  - reset polarity.
- How it differs:
  - **randfsm**: the next state is arithmetic on a credit value (an accumulator compared with a threshold), described
    in words. There is no given table.
  - **seqdetect**: it matches no pattern. A sale depends on the sum of the inputs, not their order.
  - **debounce**: it has no stability or glitch filtering.
  - **constdiv** (val) and **satarith** (train): both are combinational. vending is a sequential accumulator with a
    threshold and a reset of the credit.

## handshake: operation `valid_ready_buffer`

- Ports:
  - inputs `clk`, `rst` or `rst_n`, input valid (1 bit), input data (1-2 bits in train), output ready (1 bit);
  - outputs: input ready (1 bit), output valid (1 bit) and output data (same width as the input data).
- Parameters:
  - shape: depth 1 with data width 1 or 2, or depth 2 with data width 1 in train; depth 1 with data width 3,
    showing 0 while empty, in the eval-params region (the larger shapes need more than 1,100 checks);
  - data shown while empty: 0, or the last word that left (train only);
  - reset polarity.
- How it differs:
  - **randfsm, seqdetect, debounce**: it moves data. The outputs carry stored input words in first-in, first-out
    order, gated by a two-sided valid/ready protocol. No eval or val family stores and forwards data words.
  - **shiftreg** (train): there, data shifts on an enable. Here a word moves only when valid and ready are both 1 on
    a side, and the ready output reports occupancy.

## rrarb: operation `round_robin_arbitration`

- Ports:
  - inputs `clk`, `rst` or `rst_n`, and an N-bit request vector;
  - outputs: an N-bit one-hot grant, or a 1-bit grant-valid and a grant index.
- Parameters:
  - requesters N: 2-4 in train, 5 in the eval-params region;
  - mode: `rotate` (every edge re-arbitrates) or `hold` (the owner keeps the grant while it requests);
  - idle rule: `clear` (no request, no grant) or `park` (the grant stays where it is);
  - rotation order: up or down (up only for N = 2, where both are one order);
  - top priority after reset: requester 0 or N-1;
  - output form and reset polarity.
- How it differs:
  - **randfsm**: no table. The machine follows from a rotating-priority rule, and its states are the grant and the
    priority pointer.
  - **seqdetect, debounce, oneshot**: no pattern, no stability count, no timed pulse. The grant follows the current
    request vector and a pointer.

## lockarb: operation `locked_priority_arbitration`

- Ports:
  - inputs `clk`, `rst` or `rst_n`, an N-bit request vector and a 1-bit lock;
  - outputs: an N-bit one-hot grant, or a 1-bit grant-valid and a grant index.
- Parameters:
  - requesters N: 2-3 in train, 4 in the eval-params region;
  - priority: requester 0 highest or requester N-1 highest;
  - lock rule: `owner` (the lock keeps the grant only while the owner requests) or `always`;
  - idle rule: `clear` or `park`;
  - output form and reset polarity.
- How it differs:
  - **randfsm, seqdetect, debounce, oneshot**: as for rrarb. A fixed priority order plus a lock that freezes the
    owner, with no timing.

## syncfifo: operation `fifo_flags`

- Ports:
  - inputs `clk`, `rst` or `rst_n`, push and pop;
  - outputs: optionally the count, then full and empty, and optionally almost-full and almost-empty.
- Parameters:
  - depth: 2-12 in train, 13-16 in the eval-params region (past 12 the count output is always present, because the
    flags alone need more than 1,100 checks);
  - push and pop together when full: `refuse` (only the pop) or `pass` (both, count unchanged);
  - push and pop together when empty: `refuse` (only the push) or `pass` (both, count stays 0);
  - almost-flag margin: none, 1 or 2;
  - count output on or off; reset polarity.
- How it differs:
  - **debounce**: the count moves up and down with two request inputs and never restarts on an input change. Nothing
    measures how long an input is stable.
  - **randfsm**: no table. The hand-written `fifo4_flags` (train) is the same operation at depth 4.

## lifo: operation `lifo_stack`

- Ports:
  - inputs `clk`, `rst` or `rst_n`, push, pop and the data word;
  - outputs: optionally the count, then the top word, empty and full.
- Parameters:
  - shape (depth x width): 2x1, 3x1 or 1x2 in train, 1x3 in the eval-params region (2x2 and 4x1 need more than 1,100
    checks);
  - push and pop together: `replace` the top word, `pop_wins` or `push_wins`;
  - word shown while empty: 0, or the word the latest pop removed (`last`; train only, the 1x3 shape needs too many
    checks with it);
  - count output (depth 2 and up) and reset polarity.
- How it differs:
  - **randfsm, seqdetect, debounce**: it stores and returns data words in last-in, first-out order. No eval or val
    family stores data.
  - **handshake** (train): first-in, first-out with valid/ready there; last-in, first-out with push/pop here.

## fourphase: operation `four_phase_handshake`

- Ports:
  - inputs `clk`, `rst` or `rst_n`, start and ack;
  - outputs: req, and optionally a status bit (a one-cycle done flag, or busy).
- Parameters:
  - synchronizer flops on ack: 0-2 in train, 3 in the eval-params region (3 only without `queue`, which would pass
    the substitution budget);
  - one setup cycle before req rises, or none;
  - status output: none, done or busy;
  - `queue`: a start seen during a transfer is remembered and starts the next one;
  - reset polarity.
- How it differs:
  - **oneshot** (val): nothing has a fixed length. req stays high until ack rises, and busy lasts until ack falls, so
    every duration depends on the other side.
  - **seqdetect, debounce**: no pattern and no stability count; the synchronizer is a fixed delay of ack.

## pwm: operation `pwm_generation`

- Ports:
  - inputs `clk`, `rst` or `rst_n`, a duty word (2 or 3 bits) and optionally an enable;
  - outputs: optionally the period counter, then the PWM output.
- Parameters:
  - shape (duty width, period): 2/3, 2/4, 3/5, 3/6 or 3/8 in train, 3/7 in the eval-params region (an enable with
    period 7 or 8 needs more than 1,100 checks and is refused);
  - alignment: left (a period starts with the active cycles) or right (it ends with them);
  - active level, enable on or off, counter output on or off, reset polarity.
- How it differs:
  - **oneshot** (val): the output is periodic and free-running, never triggered.
  - **counter** (train, `modulo_counter`): the counter only sets the period. The output compares it with a duty
    input at every edge.

## Not built

- **uart_tx**: skipped on 6 Dec. A frame is a fixed-length timed sequence started by a trigger, which is close to the
  held-out one_shot operation (its busy flag would be exactly a one-shot pulse). The held-out one_shot, debounce and
  seqdetect items have no Moore table on the held side, so funcdedupe's fsm layer cannot compare a training machine
  with them, and a one-shot hidden behind an unused input could also escape the same-shape layer: families close to
  those operations are kept out by design (this section), not caught by the checker. The machine budget also limits
  the data word to 2 or 3 bits.

## Known limit

These families share their table machinery and its planted-bug kinds (wrong edge, stay, wrong reset state,
late output) with randfsm. A model trained on them practises turning prose into a Moore machine, which is the
general skill randfsm also tests. The randfsm prompt gives the table itself, and these prompts never do.
`funcdedupe.py` checks behaviour, not this skill overlap.
