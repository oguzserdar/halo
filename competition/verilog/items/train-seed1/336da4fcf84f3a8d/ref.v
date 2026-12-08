module stage_a79fc5 (
    input [7:0] state,
    input [2:0] din,
    output reg [7:0] next_state
);
  integer i;
  reg fb;
  always @* begin
    next_state = state;
    for (i = 2; i >= 0; i = i - 1) begin
      fb = next_state[7] ^ din[i];
      next_state = {next_state[6:0], 1'b0};
      if (fb) next_state = next_state ^ 8'b10100001;
    end
  end
endmodule
