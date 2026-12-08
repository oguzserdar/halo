module logic_ed256b (
    input clk,
    input srst,
    input step,
    output reg [2:0] cnt,
    output done
);
  wire last = (cnt == 3'd6);
  always @(posedge clk) begin
    if (srst) begin cnt <= 3'd0; end
    else begin
      if (step) cnt <= last ? 3'd0 : cnt + 1'b1;
    end
  end
  assign done = last;
endmodule
