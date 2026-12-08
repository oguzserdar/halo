module path_ea9814 (
    input [6:0] state,
    input din,
    output reg [6:0] next_state
);
  reg fb;
  always @* begin
    next_state = state;
    begin
      fb = next_state[0] ^ din;
      next_state = {1'b0, next_state[6:1]};
      if (fb) next_state = next_state ^ 7'b1111101;
    end
  end
endmodule
