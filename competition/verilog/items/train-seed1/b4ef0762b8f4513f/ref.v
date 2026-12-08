module unit_929882 (
    input [6:0] state,
    input [1:0] din,
    output reg [6:0] next_state
);
  integer i;
  reg fb;
  always @* begin
    next_state = state;
    for (i = 1; i >= 0; i = i - 1) begin
      fb = next_state[6] ^ din[i];
      next_state = {next_state[5:0], 1'b0};
      if (fb) next_state = next_state ^ 7'b0000111;
    end
  end
endmodule
