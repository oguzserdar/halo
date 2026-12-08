module engine_a700c5 (
    input clk,
    input reset_n,
    input enable,
    input ld,
    input [4:0] data,
    output reg [4:0] state
);
  always @(posedge clk) begin
    if (!reset_n) state <= 5'd10;
    else if (ld) state <= data;
    else if (enable) state <= {state[3:0], state[4]} ^ ({5{state[4]}} & 5'b01000);
  end
endmodule
