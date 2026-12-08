module block_18aa58 (
    input clk,
    input reset,
    input enable,
    output reg [3:0] state
);
  wire fb = state[0] ^ state[1];
  always @(posedge clk) begin
    if (reset) state <= 4'd15;
    else if (enable) state <= {fb, state[3:1]};
  end
endmodule
