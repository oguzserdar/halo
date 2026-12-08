module engine_4ff7bb (
    input clk,
    input reset_n,
    input enable,
    output reg [8:0] state
);
  wire fb = state[6] ^ state[7] ^ state[8];
  always @(posedge clk) begin
    if (!reset_n) state <= 9'd492;
    else if (enable) state <= {state[7:0], fb};
  end
endmodule
