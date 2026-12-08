module stage_3b5e5a (
    input clk,
    input reset_n,
    input enable,
    output reg [7:0] state
);
  always @(posedge clk) begin
    if (!reset_n) state <= 8'd151;
    else if (enable) state <= {state[6:0], state[7]} ^ ({8{state[7]}} & 8'b10100000);
  end
endmodule
