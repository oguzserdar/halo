module core_cbdfa5 (
    input clk,
    input reset_n,
    input enable,
    output reg [4:0] state
);
  always @(posedge clk) begin
    if (!reset_n) state <= 5'd20;
    else if (enable) state <= {state[0], state[4:1]} ^ ({5{state[0]}} & 5'b00111);
  end
endmodule
