module unit_aaa591 (
    input clk,
    input reset_n,
    input enable,
    output reg [7:0] state
);
  wire fb = state[0] ^ state[1] ^ state[4];
  always @(posedge clk) begin
    if (!reset_n) state <= 8'd152;
    else if (enable) state <= {fb, state[7:1]};
  end
endmodule
