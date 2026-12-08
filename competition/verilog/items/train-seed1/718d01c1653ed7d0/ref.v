module engine_032898 (
    input clk,
    input reset_n,
    input enable,
    output reg [7:0] state
);
  always @(posedge clk) begin
    if (!reset_n) state <= 8'd115;
    else if (enable) state <= {state[0], state[7:1]} ^ ({8{state[0]}} & 8'b01001100);
  end
endmodule
