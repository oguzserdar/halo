module stage_5defd0 (
    input clk,
    input reset,
    input enable,
    input ld,
    input [5:0] data,
    output reg [5:0] state
);
  wire fb = state[0] ^ state[2] ^ state[5];
  always @(posedge clk) begin
    if (reset) state <= 6'd51;
    else if (ld) state <= data;
    else if (enable) state <= {state[4:0], fb};
  end
endmodule
