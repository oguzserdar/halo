module unit_df32b0 (
    input [5:0] state,
    input din,
    output reg [5:0] next_state
);
  reg fb;
  always @* begin
    next_state = state;
    begin
      fb = next_state[0] ^ din;
      next_state = {1'b0, next_state[5:1]};
      if (fb) next_state = next_state ^ 6'b101110;
    end
  end
endmodule
