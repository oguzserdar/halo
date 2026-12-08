module block_6bf61e (
    input [7:0] state,
    input din,
    output reg [7:0] next_state
);
  reg fb;
  always @* begin
    next_state = state;
    begin
      fb = next_state[0] ^ din;
      next_state = {1'b0, next_state[7:1]};
      if (fb) next_state = next_state ^ 8'b10000000;
    end
  end
endmodule
