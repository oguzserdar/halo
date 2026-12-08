module engine_ff2b14 (
    input [4:0] state,
    input din,
    output reg [4:0] next_state
);
  reg fb;
  always @* begin
    next_state = state;
    begin
      fb = next_state[0] ^ din;
      next_state = {1'b0, next_state[4:1]};
      if (fb) next_state = next_state ^ 5'b11110;
    end
  end
endmodule
