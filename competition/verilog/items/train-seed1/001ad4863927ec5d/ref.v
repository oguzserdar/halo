module block_b5fbbe (
    input clk,
    input reset,
    input enable,
    output reg [5:0] state
);
  always @(posedge clk) begin
    if (reset) state <= 6'd61;
    else if (enable) state <= {state[4:0], state[5]} ^ ({6{state[5]}} & 6'b101010);
  end
endmodule
