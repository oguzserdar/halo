module core_ced03a (
    input clk,
    input reset,
    input enable,
    input ld,
    input [9:0] data,
    output reg [9:0] state
);
  wire fb = state[7] ^ state[8] ^ state[9];
  always @(posedge clk) begin
    if (reset) state <= 10'd515;
    else if (ld) state <= data;
    else if (enable) state <= {state[8:0], fb};
  end
endmodule
