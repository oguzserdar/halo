module cell_fbd15e (
    input [7:0] state,
    input [2:0] din,
    output reg [7:0] next_state
);
  integer i;
  reg fb;
  always @* begin
    next_state = state;
    for (i = 0; i < 3; i = i + 1) begin
      fb = next_state[0] ^ din[i];
      next_state = {1'b0, next_state[7:1]};
      if (fb) next_state = next_state ^ 8'b10001011;
    end
  end
endmodule
