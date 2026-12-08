module block_f4a781 (
    input clk,
    input reset,
    input enable,
    input ld,
    input [4:0] data,
    output reg [4:0] state
);
  always @(posedge clk) begin
    if (reset) state <= 5'd22;
    else if (ld) state <= data;
    else if (enable) state <= {state[0], state[4:1]} ^ ({5{state[0]}} & 5'b01000);
  end
endmodule
