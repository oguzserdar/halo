module stage_a7a396 (
    input clk,
    input srst,
    input enable,
    input bit_in,
    output reg [2:0] word
);
  always @(posedge clk) begin
    if (srst) word <= 3'd0;
    else if (enable) word <= {bit_in, word[2:1]};
  end
endmodule
