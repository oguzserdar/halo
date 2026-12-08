module block_231bab (
    input clk,
    input reset_n,
    input enable,
    input ld,
    input [5:0] data,
    output reg [5:0] state
);
  wire fb = state[0] ^ state[3];
  always @(posedge clk) begin
    if (!reset_n) state <= 6'd12;
    else if (ld) state <= data;
    else if (enable) state <= {fb, state[5:1]};
  end
endmodule
