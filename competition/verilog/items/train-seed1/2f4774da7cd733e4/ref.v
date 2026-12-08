module unit_3f7010 (
    input [5:0] state,
    input [1:0] din,
    output reg [5:0] next_state
);
  integer i;
  reg fb;
  always @* begin
    next_state = state;
    for (i = 1; i >= 0; i = i - 1) begin
      fb = next_state[5] ^ din[i];
      next_state = {next_state[4:0], 1'b0};
      if (fb) next_state = next_state ^ 6'b100001;
    end
  end
endmodule
