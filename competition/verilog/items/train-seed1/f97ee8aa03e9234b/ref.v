module engine_c9d520 (
    input [4:0] state,
    input [1:0] din,
    output reg [4:0] next_state
);
  integer i;
  reg fb;
  always @* begin
    next_state = state;
    for (i = 1; i >= 0; i = i - 1) begin
      fb = next_state[4] ^ din[i];
      next_state = {next_state[3:0], 1'b0};
      if (fb) next_state = next_state ^ 5'b10101;
    end
  end
endmodule
