module path_27b613 (
    input clk,
    input reset,
    input enable,
    output reg [7:0] state
);
  wire fb = state[4] ^ state[7];
  always @(posedge clk) begin
    if (reset) state <= 8'd91;
    else if (enable) state <= {state[6:0], fb};
  end
endmodule
