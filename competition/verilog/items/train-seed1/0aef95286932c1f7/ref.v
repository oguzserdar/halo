module unit_0a33d7 (
    input clk,
    input reset,
    input enable,
    input ld,
    input [9:0] data,
    output reg [9:0] state
);
  always @(posedge clk) begin
    if (reset) state <= 10'd730;
    else if (ld) state <= data;
    else if (enable) state <= {state[0], state[9:1]} ^ ({10{state[0]}} & 10'b0000001001);
  end
endmodule
